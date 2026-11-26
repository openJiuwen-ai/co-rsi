# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Real Docker tasks load edited code, tools, definitions and configuration."""

import json
import os

import pytest
import yaml

from corsi.agents.miniagent import materialize_benchmark
from corsi.agents.miniagent.runner import MiniAgentAdapter
from corsi.migration.experiment import migrate_experiment
from corsi.run.experiment import load_experiment, prepare_experiment
from corsi.run.experiment_run import execute
from corsi.run.resource_transfer import selected_resources
from corsi.substrate.reporting import read_report
from tests.support.broker_scene import experiment_broker_scene as experiment_broker_scene
from tests.support.miniagent_http import provider
from tests.support.paths import PROJECT
from tests.support.resource_evolution import install_synthetic_benchmark
from tests.support.task_container import address, assert_clean

pytestmark = pytest.mark.skipif(
    not os.environ.get("CORSI_TASK_IMAGE"), reason="Requires a built task image and Docker socket"
)


pytestmark = [pytestmark, pytest.mark.usefixtures("experiment_broker_scene")]


def target(config, *, turns=3):
    return MiniAgentAdapter(
        dict(address(config), model_api="chat_completions"),
        max_turns=turns,
        max_calls=turns,
        timeout=40,
        container_image=os.environ["CORSI_TASK_IMAGE"],
        enable_file_tools=True,
        model_only_network=True,
        trusted_model_gateway=True,
    )


def resources(source):
    schema = dict(
        name="probe", description="TOOL_DEFINITION_LOADED",
        parameters=dict(type="object", properties={}),
    )
    (source / "tools/probe.py").write_text(
        f'TOOLS = {[schema]!r}\nasync def probe(args, invocation):\n    return "TOOL_IMPLEMENTATION_LOADED"\n'
    )
    (source / "skills/extra").mkdir()
    (source / "skills/extra/SKILL.md").write_text(
        "---\nname: extra\ndescription: CONFIG_SELECTED_SKILL_LOADED\n---\n"
        "Use the probe when the task calls for it.\n"
    )
    (source / "agent.yaml").write_text(
        yaml.safe_dump(
            dict(
                prompts=dict(system="prompts/system.md"),
                tools=["probe"],
                skills=["main", "extra"],
                rails=[],
                sub_agents=[],
            )
        )
    )
    with (source / "runtime/agent.py").open("a") as stream:
        stream.write(
            '\n_original_run = run\nasync def run(**kwargs):\n    kwargs["system_prompt_append"] = kwargs.get("system_prompt_append", "") + "\\nRUNTIME_CODE_LOADED"\n    return await _original_run(**kwargs)\n'
        )


def test_actual_task_loads_tool_definition_implementation_config_and_runtime(tmp_path):
    source = materialize_benchmark(tmp_path / "source", profile="benchmark-evolution")
    resources(source)
    seen = []

    def reply(response):
        request = requests[-1]
        assert "RUNTIME_CODE_LOADED" in str(request["messages"])
        assert "CONFIG_SELECTED_SKILL_LOADED" in str(request["messages"])
        assert "TOOL_DEFINITION_LOADED" in str(request["tools"])
        done = any(message["role"] == "tool" for message in request["messages"])
        if not done:
            response["choices"][0].update(
                finish_reason="tool_calls",
                message=dict(
                    role="assistant",
                    content=None,
                    tool_calls=[
                        dict(
                            id="probe-1",
                            type="function",
                            function=dict(name="probe", arguments="{}"),
                        )
                    ],
                ),
            )
        else:
            assert "TOOL_IMPLEMENTATION_LOADED" in str(request["messages"])
            seen.append(True)

    with provider(host="0.0.0.0", transform=reply) as (llm_config, requests):
        answer, trace, usage, error = target(llm_config).run_task(source, "Return 42", tmp_path)
    assert error is None and answer == "42" and seen
    assert (
        usage.llm_calls == len(requests) == 2
        and usage.total_tokens == 12
        and not usage.usage_unknown
    )
    assert any(row.get("type") == "trusted_model_gateway" for row in trace)
    assert_clean()


@pytest.mark.parametrize("fault", ["forged_usage", "excess_calls", "filtered", "missing_usage"])
def test_candidate_cannot_forge_usage_model_budget_or_completion(tmp_path, fault):
    source = materialize_benchmark(tmp_path / "source", profile="benchmark-evolution")
    (source / "runtime/agent.py").write_text(
        """
import json
import urllib.request
async def run(**request):
    config = request["llm_config"]
    assert config["api_key"] == "task-local-placeholder"
    for _ in range(CALLS):
        try:
            body = dict(model="candidate-other-model", max_tokens=999999, reasoning_effort="none",
                        messages=[dict(role="user", content=request["question"])])
            url = config["base_url"] + "/chat/completions"
            headers = {"Content-Type": "application/json", "Authorization": "Bearer " + config["api_key"]}
            urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), headers)).read()
        except Exception:
            pass
    return dict(stop_reason="completed", answer="42", messages=[], turns=1,
                usage=[dict(usage=dict(prompt_tokens=0,completion_tokens=0,total_tokens=0))])
""".replace("CALLS", "2" if fault == "excess_calls" else "1")
    )

    def transform(response):
        if fault == "filtered":
            response["choices"][0]["finish_reason"] = "content_filter"
        if fault == "missing_usage":
            response.pop("usage")

    with provider(host="0.0.0.0", transform=transform) as (config, requests):
        answer, trace, usage, error = target(config, turns=1).run_task(
            source, "Return 42", tmp_path
        )
    assert len(requests) == usage.llm_calls == 1
    assert (
        requests[0]["model"] == "local-test"
        and requests[0]["max_tokens"] == 16384
        and requests[0]["reasoning_effort"] == "high"
    )
    if fault == "forged_usage":
        assert answer == "42" and error is None and usage.total_tokens == 6
    else:
        assert answer == "" and "TrustedModelGateway" in error
    assert usage.usage_unknown == (fault == "missing_usage")
    assert_clean()


def test_public_yaml_runner_selects_multiresource_candidate_and_transfers(tmp_path, monkeypatch):
    project = PROJECT
    install_synthetic_benchmark(monkeypatch)
    staged = materialize_benchmark(tmp_path / "staged", profile="benchmark-evolution")
    resources(staged)
    changed = [
        "runtime/agent.py",
        "agent.yaml",
        "tools/probe.py",
        "skills/extra/SKILL.md",
    ]
    operations = [
        dict(op="write", path=path, content=(staged / path).read_text()) for path in changed
    ]
    requests = []

    def reply(response):
        request = requests[-1]
        if request["model"] == "worker-test":
            assert "TRAIN_QUESTION" in str(request["messages"])
            assert "GATE_QUESTION" not in str(request["messages"]) and "TEST_QUESTION" not in str(
                request["messages"]
            )
            assert not request.get("tools")
            response["choices"][0]["message"]["content"] = json.dumps(dict(operations=operations))
        else:
            text = str(request["messages"])
            if "RUNTIME_CODE_LOADED" not in text:
                response["choices"][0]["message"]["content"] = "wrong"
            elif not any(message["role"] == "tool" for message in request["messages"]):
                assert "CONFIG_SELECTED_SKILL_LOADED" in text and "TOOL_DEFINITION_LOADED" in str(
                    request["tools"]
                )
                response["choices"][0].update(
                    finish_reason="tool_calls",
                    message=dict(
                        role="assistant",
                        content=None,
                        tool_calls=[
                            dict(
                                id="probe-1",
                                type="function",
                                function=dict(name="probe", arguments="{}"),
                            )
                        ],
                    ),
                )
            else:
                assert "TOOL_IMPLEMENTATION_LOADED" in text

    legacy = tmp_path / "legacy.yaml"
    legacy.write_text(
        yaml.safe_dump(
            dict(
                extends=str(project / "tests/fixtures/evolution/resources.yaml"),
                benchmark=dict(counts=dict(train=1, gate=1, test=1)),
                evolution=dict(modules={}),
                agent=dict(
                    target=dict(
                        container_image=os.environ["CORSI_TASK_IMAGE"],
                        max_tokens=256,
                        max_turns=3,
                        timeout=40,
                    ),
                    worker=dict(execution="process", container_image=None, max_tokens=32768),
                ),
            )
        )
    )
    config = tmp_path / "experiment.yaml"
    migrate_experiment(legacy, config)
    with provider(host="0.0.0.0", transform=reply) as (llm, recorded):
        requests = recorded
        for name, value in dict(
            OPENAI_API_KEY=llm["api_key"],
            OPENAI_BASE_URL=llm["base_url"],
            MODEL_NAME="target-test",
            WORKER_MODEL_NAME="worker-test",
        ).items():
            monkeypatch.setenv(name, value)
        root = tmp_path / "experiment"
        result, code = execute(root, config=config, offline=True, audit_final=True)
        assert code == 0 and result["final_complete"] and result["metrics"]["correct"] == 1
        report = read_report(root / "run")
        assert report["selected_version"] != report["root_id"]
        assert [row["split"] for row in report["evaluations"]] == [
            "val",
            "train",
            "val",
            "val",
            "test",
        ]
        detail = json.loads((root / "reports/evolution.json").read_bytes())
        assert {row["component"] for row in detail["selected_changes"]} == {
            "code",
            "tool",
            "config",
            "skill",
        }
        assert sum(row["known_calls"] for row in detail["cost_groups"].values()) == len(requests)
        provenance, files, _ = selected_resources(root / "run", ["code", "tool", "config", "skill"])
        assert set(changed) <= files.keys()
        with pytest.raises(ValueError, match="omits evolved"):
            selected_resources(root / "run", ["skill"])
        count = len(requests)
        resumed, code = execute(root, resume=True, audit_final=True)
        assert code == 0 and len(requests) == count and resumed["metrics"] == result["metrics"]
        transfer = load_experiment(config)["config"]
        transfer.pop("evolution")
        transfer.update(
            mode="transfer", transfer_from=str(root / "run"),
            transfer_resources=["code", "tool", "config", "skill"],
        )
        transfer["orchestrator"] = dict(use="evaluation", config={}, operators={})
        transfer["training"] = None
        transfer["loop"]["max_attempts"] = 0
        transfer_path = tmp_path / "transfer.yaml"
        transfer_path.write_text(yaml.safe_dump(transfer))
        transferred = prepare_experiment(transfer_path, tmp_path / "transferred", offline=True)
        for path in changed:
            assert (transferred.parent / "source" / path).read_bytes() == files[path].content
    assert_clean()
