# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Synthetic algorithm evidence with real Jiuwen Tasks, native Workers and Broker.

This scene proves method/resource/isolation wiring, not the six real benchmark
graders. Release data and registered grader evidence live in baseline tests.
"""

import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from corsi.adapters.benchmarks.reference_answer import ReferenceAnswerBenchmark
from corsi.adapters.benchmarks.registry import BENCHMARKS
from corsi.run.experiment_run import execute
from corsi.run.resource_transfer import selected_resources
from tests.support.experiment_configs import configuration, write_single_config
from tests.support.jiuwenswarm_broker import jiuwenswarm_broker
from tests.support.miniagent_http import provider
from tests.support.resource_evolution import SyntheticBenchmark

PROJECT = Path(__file__).parents[2]
TARGET_MODEL = "jiuwen-method-target"
WORKER_MODEL = "jiuwen-method-worker"
PRIVATE = (
    "VAL_QUESTION_",
    "TEST_QUESTION_",
    "GATE_PRIVATE_ANSWER_8b9a",
    "SEALED_PRIVATE_ANSWER_f8a2",
    "GATE_PRIVATE_FEEDBACK_2cf1",
    "SEALED_PRIVATE_FEEDBACK_784b",
    "GATE_QUESTION_",
    "SEALED_QUESTION_",
)
_SOURCES = {}


class MethodSmoke(ReferenceAnswerBenchmark):
    def grade(self, task, output, *, timeout):
        result = super().grade(task, output, timeout=timeout)
        marker = {"val": PRIVATE[4], "test": PRIVATE[5]}.get(task.split, "TRAIN_PUBLIC_FEEDBACK")
        return dict(result, public_feedback=dict(marker=marker))


class MethodBenchmark(SyntheticBenchmark):
    def prepare(self, destination, cache, options, *, offline, cancelled):
        super().prepare(destination, cache, options, offline=offline, cancelled=cancelled)
        for split, expected in (("val", PRIVATE[2]), ("test", PRIVATE[3])):
            path = Path(destination) / (split + ".jsonl")
            rows = [
                dict(json.loads(line), expected=expected) for line in path.read_text().splitlines()
            ]
            path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        root = Path(destination)
        (root / "manifest.json").write_text(
            json.dumps(
                dict(
                    sha256={
                        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                        for path in root.glob("*.jsonl")
                    }
                )
            ),
            encoding="utf-8",
        )

    def adapter(self, options):
        return dict(
            module=__name__,
            name="MethodSmoke",
            config={split: f"dataset/{split}.jsonl" for split in ("train", "val", "test")},
        )


def _synthetic_source(monkeypatch, benchmark):
    """Patch only this source; real transfer targets retain release preparation."""
    from corsi.run import experiment

    monkeypatch.setitem(BENCHMARKS, benchmark, MethodBenchmark(**vars(BENCHMARKS[benchmark])))
    original = experiment.plan_experiment

    def planned(*args, **kwargs):
        plan = original(*args, **kwargs)
        if plan["resolved"]["config"]["benchmark"]["name"] == benchmark:
            plan["data_plan"] = dict(benchmark="synthetic", cache_key="synthetic", files={})
            plan["generated_resources"] += [
                dict(
                    field="evaluation.benchmark.config." + split,
                    path=str(Path(plan["base_dir"]) / "dataset" / (split + ".jsonl")),
                    kind="file",
                )
                for split in ("train", "val", "test")
            ]
        return plan

    monkeypatch.setattr(experiment, "plan_experiment", planned)


def _reply(method, marker, calls, workers):
    def reply(response):
        request = calls[-1]
        text = json.dumps(request["messages"])
        choice = response["choices"][0]
        if request["model"] != WORKER_MODEL:
            answer = "wrong"
            if marker in text:
                answer = (
                    PRIVATE[2] if PRIVATE[0] in text else PRIVATE[3] if PRIVATE[1] in text else "42"
                )
            choice["message"]["content"] = answer
            return
        workers.append(request)
        assert not any(canary in text for canary in PRIVATE), (
            "Private Gate/Sealed data reached the Worker"
        )
        # MiniAgent removes tool schemas for its last budgeted final-answer
        # pass, while retaining the actual tool transcript in messages.
        editing = request.get("tools") or any(
            message["role"] == "tool" for message in request["messages"]
        )
        if method == "ahe" and editing:
            tool_messages = [
                message for message in request["messages"] if message["role"] == "tool"
            ]
            index = len(tool_messages)
            if index < 3:
                name = "write_file" if index == 1 else "read_file"
                arguments = dict(path="prompts/system.md")
                if name == "write_file":
                    arguments["content"] = "Apply reusable supplied-context reasoning. " + marker
                choice.update(
                    finish_reason="tool_calls",
                    message=dict(
                        role="assistant",
                        content=None,
                        tool_calls=[
                            dict(
                                id="method-edit-" + str(index),
                                type="function",
                                function=dict(name=name, arguments=json.dumps(arguments)),
                            )
                        ],
                    ),
                )
                return
            manifest = dict(
                failure_evidence=["train-0"],
                root_cause="Train instruction is underspecified",
                targeted_fix="Reusable reasoning instruction",
                changes=[dict(path="prompts/system.md", fix_tasks=["train-0"], risk_tasks=[])],
            )
            choice["message"]["content"] = "<MANIFEST>" + json.dumps(manifest) + "</MANIFEST>"
            return
        assert not request.get("tools"), "Jiuwen ask/diagnostic Worker unexpectedly has tools"
        if "[AHE: debug" in text:
            output = "Train evidence suggests a focused reusable instruction correction."
        elif "[ACE: reflect]" in text:
            output = dict(
                reasoning="The Train response is wrong",
                key_insight="Add a general reasoning rule",
                bullet_tags=[],
            )
        elif "[ACE: curate]" in text:
            output = dict(
                reasoning="Grounded Train correction",
                operations=[dict(type="ADD", section="general", content=marker)],
            )
        elif any(
            label in text
            for label in (
                "[GEPA: diagnose]",
                "[OPRO: diagnose]",
                "Diagnose the visible parent implementation",
            )
        ):
            output = dict(
                summary="Current Train evidence supports an instruction change",
                findings=[
                    dict(
                        observation="Train response was incorrect",
                        hypothesis="Clarify reusable reasoning",
                        task_ids=["train-0"],
                        paths=["prompts/system.md"],
                        components=["instructions" if method == "component_rca" else "instruction"],
                        insufficient_evidence="",
                    )
                ],
            )
        else:
            output = dict(
                operations=[
                    dict(
                        op="write",
                        path="prompts/system.md",
                        content="Apply reusable supplied-context reasoning. " + marker,
                    )
                ]
            )
        choice["message"]["content"] = output if isinstance(output, str) else json.dumps(output)

    return reply


def run_method_source(
    destination, benchmark, method, *, image=None, environment=None, target_backend="jiuwenswarm"
):
    """Run once per process and reuse completed sources for frozen-transfer tests."""
    image = image or os.environ.get("CORSI_JIUWEN_TASK_IMAGE")
    if not image:
        pytest.skip("Select an explicit Jiuwen Task image and mount Docker socket")
    environment = environment or os.environ.get(
        "CORSI_JIUWEN_ENVIRONMENT", "/opt/corsi-backends/jiuwenswarm"
    )
    worker_image = os.environ.get(
        "CORSI_MINI_CONTAINER_WORKER_IMAGE"
        if method == "ahe" or target_backend == "miniagent"
        else "CORSI_JIUWEN_CONTAINER_WORKER_IMAGE"
    )
    key = (image, environment, benchmark, method, worker_image, target_backend)
    cached = _SOURCES.get(key)
    if cached is not None and (cached.root / "reports/report.json").is_file():
        return SimpleNamespace(**dict(vars(cached), cached=True))
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    marker = "JIUWEN_METHOD_" + benchmark.upper() + "_" + method.upper()
    path = destination / "source.yaml"
    task_options = dict(
        container_image=image, max_tokens=256, max_turns=1, max_calls=10, timeout=120
    )
    worker_options = dict(
        max_tokens=4096, max_turns=1, max_calls=10, timeout=120, upstream_stream=True
    )
    if worker_image:
        worker_options["container_image"] = worker_image
    agent = dict(target=task_options, worker=worker_options)
    if target_backend == "jiuwenswarm":
        agent["environment"] = environment
    config = configuration(
        benchmark=benchmark,
        method="component" if method == "component_rca" else method,
        mode="evolution",
        harness=target_backend,
        dataset="sampled",
        overrides=dict(
            benchmark=dict(counts=dict(train=1, gate=1, sealed=1)),
            agent=agent,
            loop=dict(stage_timeout=600, total_timeout=1800),
            evaluation=dict(execution_timeout=150, total_timeout=600, recovery=dict(max_retries=0)),
        ),
    )
    algorithm_settings = dict(
        gepa=dict(num_epochs=1, reflection_minibatch_size=1),
        ace=dict(num_epochs=1, batch_size=1, max_steps=1, max_reflection_rounds=1, eval_steps=1),
        opro=dict(candidate_count=1),
        ahe=dict(max_steps=1, use_debugger=True, debugger_max_tasks=1),
    )
    if method == "component_rca":
        config["training"] = dict(num_epochs=1, batch_size=1)
    else:
        config["orchestrator"]["config"].update(algorithm_settings[method])
        if method in ("gepa", "opro"):
            config["loop"]["max_attempts"] = 1
        if method == "ahe":
            config["agent"]["worker"].update(edit_max_turns=4, edit_timeout=120)
    from corsi.run.experiment import _bind_evolution

    _bind_evolution(config, {})
    write_single_config(path, dict(config, schema_version=1))
    calls, workers = [], []
    scripted = None

    def respond(response):
        scripted(response)

    root = destination / "experiment"
    with pytest.MonkeyPatch.context() as patch:
        _synthetic_source(patch, benchmark)
        with (
            provider(host="0.0.0.0", transform=respond) as (llm, recorded),
            jiuwenswarm_broker(
                destination, patch, llm, image=image, model_name=TARGET_MODEL, timeout=120,
                worker_image=worker_image, worker_model=WORKER_MODEL if worker_image else None,
            ) as scene,
        ):
            calls = recorded
            scripted = _reply(method, marker, calls, workers)
            for name, value in dict(
                OPENAI_API_KEY=scene.llm["api_key"],
                OPENAI_BASE_URL=scene.llm["base_url"],
                MODEL_NAME=TARGET_MODEL,
                WORKER_MODEL_NAME=WORKER_MODEL,
            ).items():
                patch.setenv(name, value)
            prepared, code = execute(root, config=path, offline=True, prepare_only=True)
            assert code == 0 and prepared["model_calls"] == 0 and not calls
            result, code = execute(root, resume=True, offline=True, audit_final=True)
            report = json.loads((root / "reports/report.json").read_bytes())
            assert code == 0 and result["final_complete"] and result["metrics"]["correct"] == 1, (
                dict(result=result, attempts=report["attempts"])
            )
            before = len(calls)
            broker_records = set(scene.state.glob("*.json"))
            restored, code = execute(root, resume=True, offline=True, audit_final=True)
            assert code == 0 and restored["metrics"] == result["metrics"] and len(calls) == before
            assert restored["usage"] == result["usage"]
            assert set(scene.state.glob("*.json")) == broker_records
            if worker_image:
                receipts = [json.loads(path.read_bytes()) for path in scene.state.glob("*.json")]
                worker_receipts = [receipt for receipt in receipts if ":worker:" in receipt["execution_id"]]
                assert worker_receipts
                if method == "ahe":
                    assert sum(receipt["result_paths"] == ["workspace"] for receipt in worker_receipts) == 1
    _, files, _ = selected_resources(root / "run", ["prompt"])
    selected = SimpleNamespace(
        root=root,
        result=result,
        report=report,
        calls=calls,
        workers=workers,
        marker=marker,
        selected_prompt=files["prompts/system.md"].content,
        task_options=task_options,
        worker_options=worker_options,
        environment=environment,
        cached=False,
    )
    _SOURCES[key] = selected
    return selected
