# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Real Task/Worker dual-resource edits and frozen transfer; local HTTP only."""

import json
import os
import re
from pathlib import Path

import pytest
import yaml

from corsi.run.experiment import _bind_evolution
from corsi.run.experiment_run import execute
from corsi.run.resource_transfer import selected_resources
from tests.support.experiment_configs import configuration, write_single_config
from tests.support.jiuwenswarm_broker import jiuwenswarm_broker
from tests.support.jiuwenswarm_methods import PRIVATE, TARGET_MODEL, WORKER_MODEL, _synthetic_source
from tests.support.miniagent_http import provider
from tools.verify_experiment_pair import verify

pytestmark = pytest.mark.skipif(
    not os.environ.get("CORSI_JIUWEN_TASK_IMAGE"),
    reason="Select an explicit native Skill Task image",
)
SKILL_PATH = "skills/strict_output/SKILL.md"  # Seed fixture only; production scope comes from YAML.


def tool(choice, name, args, index):
    choice.update(
        finish_reason="tool_calls",
        message=dict(
            role="assistant",
            content=None,
            tool_calls=[
                dict(
                    id="skill-" + str(index),
                    type="function",
                    function=dict(name=name, arguments=json.dumps(args)),
                )
            ],
        ),
    )


@pytest.mark.parametrize("method", ["component", "ahe"])
def test_native_dual_resource_candidate_and_frozen_transfer(tmp_path, monkeypatch, method):
    image = os.environ["CORSI_JIUWEN_TASK_IMAGE"]
    environment = os.environ.get("CORSI_JIUWEN_ENVIRONMENT", "/opt/corsi-backends/jiuwenswarm")
    prompt_marker = "PUBLIC_PROMPT_EDIT_32c19"
    skill_marker = "PUBLIC_SKILL_EDIT_285a1"
    replacements = {
        "prompts/system.md": "Use reusable supplied-context reasoning. " + prompt_marker,
        SKILL_PATH: "---\nname: strict_output\ndescription: Read the answer format Skill.\n---\nUse "
        + skill_marker
        + " reusable formatting.\n",
        "agent.yaml": yaml.safe_dump(
            dict(
                mode="agent.work.normal",
                tools=["read_file"],
                skills=["strict_output"],
                prompts=dict(system="prompts/system.md"),
            )
        ),
    }
    task_options = dict(
        container_image=image, max_tokens=256, max_turns=3, max_calls=10, timeout=120
    )
    common = dict(
        agent=dict(
            environment=environment,
            target=task_options,
            worker=dict(
                max_tokens=4096, max_turns=1, max_calls=30, timeout=120, upstream_stream=True
            ),
        ),
        benchmark=dict(counts=dict(train=1, val=1, test=1)),
        loop=dict(stage_timeout=600, total_timeout=1800),
        evaluation=dict(execution_timeout=150, total_timeout=600, recovery=dict(max_retries=0)),
    )
    config = configuration(
        benchmark="searchqa",
        harness="jiuwenswarm",
        method=method,
        mode="evolution",
        dataset="sampled",
        overrides=common,
    )
    if method == "component":
        config["training"] = dict(num_epochs=1, batch_size=1)
    else:
        config["orchestrator"]["config"].update(max_steps=1, use_debugger=True, debugger_max_tasks=1)
        config["agent"]["worker"].update(edit_max_turns=10, edit_timeout=120)
    _bind_evolution(config, {})
    path = tmp_path / "source.yaml"
    path.write_text(yaml.safe_dump(config))
    write_single_config(path, yaml.safe_load(path.read_text()))
    root = tmp_path / "source"
    calls = []
    workers = []

    def reply(response):
        request = calls[-1]
        text = json.dumps(request["messages"])
        choice = response["choices"][0]
        if request["model"] == WORKER_MODEL:
            workers.append(request)
            assert not any(canary in text for canary in PRIVATE)
            editing = request.get("tools") or any(m["role"] == "tool" for m in request["messages"])
            if method == "ahe" and editing:
                count = sum(m["role"] == "tool" for m in request["messages"])
                sequence = [
                    ("read_file", "prompts/system.md"),
                    ("write_file", "prompts/system.md"),
                    ("read_file", SKILL_PATH),
                    ("write_file", SKILL_PATH),
                    ("read_file", "agent.yaml"),
                    ("write_file", "agent.yaml"),
                    ("read_file", "prompts/system.md"),
                    ("read_file", SKILL_PATH),
                    ("read_file", "agent.yaml"),
                ]
                if count < len(sequence):
                    name, selected = sequence[count]
                    args = dict(path=selected)
                    if name == "write_file":
                        args["content"] = replacements[selected]
                    tool(choice, name, args, count)
                    return
                output = (
                    "<MANIFEST>"
                    + json.dumps(
                        dict(
                            failure_evidence=["train-0"],
                            root_cause="Train format unclear",
                            targeted_fix="Reusable instruction and Skill",
                            changes=[
                                dict(path=p, fix_tasks=["train-0"], risk_tasks=[])
                                for p in replacements
                            ],
                        )
                    )
                    + "</MANIFEST>"
                )
            elif "[AHE: debug" in text:
                output = "Train evidence supports a reusable formatting correction."
            elif "Diagnose the visible parent implementation" in text:
                output = json.dumps(
                    dict(
                        summary="Train response incorrect",
                        findings=[
                            dict(
                                observation="Wrong Train response",
                                hypothesis="Clarify instruction and formatting",
                                task_ids=["train-0"],
                                paths=list(replacements),
                                components=["instructions", "resource_selection"],
                                insufficient_evidence="",
                            )
                        ],
                    )
                )
            else:
                output = json.dumps(
                    dict(
                        operations=[
                            dict(op="write", path=p, content=v) for p, v in replacements.items()
                        ]
                    )
                )
            choice["message"]["content"] = output
            return
        assert request["model"] == TARGET_MODEL
        results = [m for m in request["messages"] if m["role"] == "tool"]
        if not results:
            paths = re.findall(
                r'(/[^\s`"<>]+/skills/strict_output/SKILL\.md)', text.replace("\\n", "\n")
            )
            assert paths, "Native Skill section must advertise the actual file path"
            tool(choice, "read_file", dict(file_path=paths[0]), 1)
            return
        success = prompt_marker in text and skill_marker in text
        choice["message"]["content"] = (
            (PRIVATE[2] if PRIVATE[0] in text else PRIVATE[3] if PRIVATE[1] in text else "42")
            if success
            else "wrong"
        )

    with (
        provider(host="0.0.0.0", transform=reply) as (llm, recorded),
        jiuwenswarm_broker(
            tmp_path, monkeypatch, llm, image=image, model_name=TARGET_MODEL, timeout=120
        ) as scene,
    ):
        calls = recorded
        for name, value in dict(
            OPENAI_API_KEY=scene.llm["api_key"],
            OPENAI_BASE_URL=scene.llm["base_url"],
            MODEL_NAME=TARGET_MODEL,
            WORKER_MODEL_NAME=WORKER_MODEL,
        ).items():
            monkeypatch.setenv(name, value)
        with pytest.MonkeyPatch.context() as source_patch:
            _synthetic_source(source_patch, "searchqa")
            prepared, code = execute(root, config=path, offline=True, prepare_only=True)
            assert code == 0 and prepared["model_calls"] == 0 and not calls
            result, code = execute(root, resume=True, offline=True, audit_final=True)
            errors = []
            for fact_path in (root / "run/evaluations").rglob("*.json"):
                fact = json.loads(fact_path.read_bytes())
                if fact.get("kind") == "report":
                    for item in fact["report"]["items"]:
                        for record in item.get("calls", []):
                            if record.get("error"):
                                errors.append(
                                    dict(
                                        stage=record["stage"],
                                        error=record["error"],
                                        output_error=record.get("failure_facts", {})
                                        .get("output", {})
                                        .get("error"),
                                    )
                                )
            assert code == 0 and result["final_complete"] and result["metrics"]["correct"] == 1, (
                errors
            )
            report = json.loads((root / "reports/report.json").read_bytes())
            assert report["selected_version"] != report["root_id"]
            _, selected, _ = selected_resources(root / "run", ["prompt", "skill", "config"])
            assert set(selected) == set(replacements)
            assert all(selected[p].content == text.encode() for p, text in replacements.items())
            before = len(calls)
            restored, code = execute(root, resume=True, offline=True, audit_final=True)
            assert code == 0 and restored["usage"] == result["usage"] and len(calls) == before
        assert workers and any("TRAIN_QUESTION_" in json.dumps(r["messages"]) for r in workers)
        recipe = yaml.safe_load((root / "input/recipe.yaml").read_text())
        from corsi.contracts.models import ScopeSpec
        from corsi.substrate.storage.scope_guard import ScopeGuard

        scope = ScopeGuard(
            ScopeSpec(
                recipe["scope"]["editable"],
                recipe["scope"]["readonly"],
                recipe["scope"]["no_access"],
            )
        )
        assert all(scope.resolve(p) == "editable" for p in replacements)
        assert scope.resolve("config/config.yaml") == "no_access"
        if method == "component":
            cache = Path(os.environ["CORSI_DATASET_CACHE"]) / "nq"
            baseline = tmp_path / "nq-baseline"
            frozen = tmp_path / "nq-frozen"
            for destination, transfer in ((baseline, False), (frozen, True)):
                options = configuration(
                    benchmark="nq",
                    harness="jiuwenswarm",
                    method="component",
                    mode="baseline",
                    dataset="sampled",
                    overrides=common,
                )
                if transfer:
                    options.update(
                        transfer_from=str(root / "run"),
                        transfer_resources=["prompt", "skill", "config"],
                    )
                entry = tmp_path / (destination.name + ".yaml")
                entry.write_text(yaml.safe_dump(options))
                write_single_config(entry, yaml.safe_load(entry.read_text()))
                start = len(workers)
                outcome, code = execute(
                    destination, config=entry, offline=True, dataset_cache=cache, evaluate_only=True
                )
                assert code == 0 and outcome["final_complete"] and len(workers) == start
            proof = verify(baseline, frozen, source_run=root / "run", require_complete=True)
            assert proof["passed"] and proof["changed_input_files"] == sorted(replacements)
            for p, text in replacements.items():
                assert (frozen / "input/source" / p).read_bytes() == text.encode()
