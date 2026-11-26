# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Real public YAML/Runner and native HTTP processes; no external model service."""

import json
from dataclasses import replace

import pytest
import yaml

from corsi.adapters.workers.client import AgentClient
from corsi.agents.registry import HARNESSES
from corsi.cli import main
from corsi.reports.comparison import check_inputs
from corsi.run import experiment_run, harness
from corsi.run.experiment import load_experiment, prepare_experiment
from corsi.run.experiment_run import execute
from corsi.run.resource_transfer import selected_resources
from corsi.substrate.reporting import read_report
from tests.support.experiment_configs import write_single_config
from tests.support.miniagent_http import provider
from tests.support.paths import PROJECT
from tests.support.resource_evolution import install_synthetic_benchmark


@pytest.fixture
def offline_scene(monkeypatch):
    monkeypatch.setitem(
        HARNESSES,
        "miniagent",
        replace(HARNESSES["miniagent"], target="tests.support.resource_evolution:LocalTarget"),
    )
    install_synthetic_benchmark(monkeypatch)


@pytest.mark.parametrize("kind", ["skill", "joint"])
def test_public_resource_evolution_selected_audit_transfer_cost_and_resume(
    tmp_path, monkeypatch, offline_scene, kind
):
    worker_requests, requests = [], []
    marker = "EVOLVED_GENERAL_RULE"

    def transform(response):
        request = requests[-1]
        text = str(request["messages"])
        if request["model"] == "worker-test":
            worker_requests.append(request)
            assert not request.get("tools")
            assert "GATE_QUESTION" not in text and "TEST_QUESTION" not in text
            assert "TRAIN_QUESTION" in text
            if kind == "skill":
                output = dict(edits=[dict(op="append", path="skills/main/SKILL.md", content=marker)])
            else:
                output = dict(
                    operations=[
                        dict(op="write", path="prompts/system.md", content=marker),
                        dict(op="write", path="skills/main/SKILL.md",
                             content="---\nname: main\ndescription: Evidence procedure\n---\n" + marker),
                    ]
                )
            response["choices"][0]["message"]["content"] = json.dumps(output)
        elif not any(message["role"] == "tool" for message in request["messages"]):
            response["choices"][0].update(
                finish_reason="tool_calls",
                message={"role": "assistant", "content": None, "tool_calls": [{
                    "id": "read", "type": "function",
                    "function": {"name": "read_skill", "arguments": '{"skill":"main"}'},
                }]},
            )
        else:
            evidence = [message["content"] for message in request["messages"] if message["role"] == "tool"]
            response["choices"][0]["message"]["content"] = "42" if any(marker in row for row in evidence) else "wrong"

    config = tmp_path / "experiment.yaml"
    config.write_text(
        yaml.safe_dump(
            dict(
                extends=str(PROJECT / f"tests/fixtures/evolution/{kind}.yaml"),
                benchmark=dict(counts=dict(train=1, gate=1, test=1)),
                agent=dict(
                    target=dict(max_turns=2, max_tokens=256),
                    worker=dict(execution="process", container_image=None, max_tokens=512),
                ),
            )
        )
    )
    write_single_config(config, yaml.safe_load(config.read_text()))
    root = tmp_path / "experiment"
    baseline = tmp_path / "initial"
    source = config.read_bytes()
    with provider(transform=transform) as (llm, recorded):
        requests = recorded
        for key, value in dict(
            OPENAI_API_KEY=llm["api_key"],
            OPENAI_BASE_URL=llm["base_url"],
            MODEL_NAME="target-test",
        ).items():
            monkeypatch.setenv(key, value)
        monkeypatch.delenv("WORKER_MODEL_NAME", raising=False)
        def unexpected_worker(*args, **kwargs):
            pytest.fail("Initial evaluation tried to assemble or initialize a Worker")

        def interrupt(*args, **kwargs):
            raise InterruptedError("Interrupted before inputs were published")

        with monkeypatch.context() as scoped:
            scoped.setattr(harness, "worker_configuration", unexpected_worker)
            scoped.setattr(AgentClient, "__init__", unexpected_worker)
            with scoped.context() as interrupted:
                interrupted.setattr(experiment_run, "prepare_validated_experiment", interrupt)
                assert main([
                    "evaluate", "--config", str(config), "--output", str(baseline), "--offline"
                ]) == 1
            assert not requests and not (baseline / "input").exists()
            frozen = json.loads((baseline / "reports/experiment.json").read_text())
            assert frozen["operation"] == "evaluate"
            assert frozen["experiment"] == load_experiment(config)
            assert config.read_bytes() == source
            moved = config.rename(config.with_suffix(".moved"))
            receipt = baseline / "reports/experiment.json"
            receipt.write_text(json.dumps(dict(frozen, operation="run")))
            assert main(["run", "--resume", "--output", str(baseline), "--offline"]) == 2
            assert not requests and not (baseline / "input").exists()
            receipt.write_text(json.dumps(frozen))
            assert main(["prepare", "--resume", "--output", str(baseline), "--offline"]) == 0
            assert not requests
            assert main(["evaluate", "--resume", "--output", str(baseline), "--offline"]) == 0
            assert main(["run", "--resume", "--output", str(baseline)]) == 0
        moved.rename(config)
        initial = read_report(baseline / "run")
        assert initial["mode"] == "frozen_evaluation"
        assert initial["selected_version"] == initial["root_id"]
        assert [e["split"] for e in initial["evaluations"]] == ["test"]
        assert not initial["attempts"] and len(requests) == 2
        effective = yaml.safe_load((baseline / "input/recipe.yaml").read_text())
        assert effective["worker"] is None and effective["loop"]["max_attempts"] == 0
        assert effective["orchestrator"]["use"] == "evaluation"
        assert "基线（未演进）" in (baseline / "README.md").read_text()

        monkeypatch.setenv("WORKER_MODEL_NAME", "worker-test")
        if kind == "skill":
            prepared, code = execute(root, config=config, offline=True, prepare_only=True)
            assert code == 0 and prepared["model_calls"] == 0 and len(requests) == 2
            assert main(["evaluate", "--resume", "--output", str(root)]) == 2
            result, code = execute(root, resume=True, audit_final=True)
        else:
            result, code = execute(root, config=config, offline=True, audit_final=True)
        assert code == 0 and result["final_complete"] and result["metrics"]["correct"] == 1
        assert len(worker_requests) == 1
        report = read_report(root / "run")
        assert report["root_id"] == initial["root_id"]
        check_inputs(baseline, root)
        assert config.read_bytes() == source
        assert report["selected_version"] != report["root_id"]
        assert [e["split"] for e in report["evaluations"]] == ["val", "train", "val", "val", "test"]
        detail = json.loads((root / "reports/evolution.json").read_text())
        assert {c["component"] for c in detail["selected_changes"]} == (
            {"skill"} if kind == "skill" else {"skill", "prompt"}
        )
        assert (
            sum(v["known_tokens"] for v in detail["cost_groups"].values())
            == result["usage"]["known_tokens"]
        )
        assert detail["cost_groups"]["test"]["known_calls"] == 2
        count = len(requests)
        resumed, code = execute(root, resume=True, audit_final=True)
        assert code == 0 and resumed["metrics"] == result["metrics"] and len(requests) == count
        historical = [
            "evaluate", "--output", str(root), "--snapshot", report["root_id"],
            "--split", "val", "--evaluation-id", "historical-root-check",
        ]
        assert main(historical) == 0 and len(requests) == count + 2
        assert main(historical) == 0 and len(requests) == count + 2
        updated = read_report(root / "run")
        assert updated["selected_version"] == report["selected_version"]
        assert next(
            e for e in updated["evaluations"] if e["evaluation_id"] == "historical-root-check"
        )["snapshot_id"] == report["root_id"]
        requested = ["skill"] if kind == "skill" else ["prompt", "skill"]
        provenance, files, _ = selected_resources(root / "run", requested)
        assert files["skills/main/SKILL.md"].content.endswith(
            marker.encode() + (b"\n" if kind == "skill" else b"")
        )
        with pytest.raises(ValueError, match="omits evolved"):
            selected_resources(root / "run", ["prompt"])
        transfer = load_experiment(config)["config"]
        transfer.pop("evolution")
        transfer.update(transfer_from=str(root / "run"), transfer_resources=requested)
        transfer["loop"]["max_attempts"] = 0
        transfer["orchestrator"] = dict(use="evaluation", config={}, operators={})
        transfer["training"] = None
        transfer_path = tmp_path / "transfer.yaml"
        transfer_path.write_text(yaml.safe_dump(transfer))
        target_recipe = prepare_experiment(transfer_path, tmp_path / "transferred", offline=True)
        assert (target_recipe.parent / "source/skills/main/SKILL.md").read_bytes() == files[
            "skills/main/SKILL.md"
        ].content
        assert (
            json.loads((target_recipe.parent / "transfer-provenance.json").read_text())[
                "selected_version"
            ]
            == provenance["selected_version"]
        )
    assert any(
        "TEST_QUESTION" in str(r["messages"]) and marker in str(r["messages"])
        for r in requests
        if r["model"] == "target-test"
    )


@pytest.mark.parametrize("fault", ["invalid", "empty", "unknown", "filter", "budget"])
def test_resource_failure_is_visible_and_does_not_promote(
    tmp_path, monkeypatch, offline_scene, fault
):
    requests = []

    def transform(response):
        if requests[-1]["model"] == "worker-test":
            if fault == "unknown":
                response.pop("usage")
            elif fault == "filter":
                response["choices"][0].update(
                    finish_reason="content_filter", message=dict(role="assistant", content=None)
                )
            else:
                response["choices"][0]["message"]["content"] = (
                    "invalid" if fault == "invalid" else '{"edits":[]}'
                )
        else:
            response["choices"][0]["message"]["content"] = "wrong"

    config = tmp_path / "bad.yaml"
    config.write_text(
        yaml.safe_dump(
            dict(
                extends=str(PROJECT / "tests/fixtures/evolution/skill.yaml"),
                benchmark=dict(counts=dict(train=1, gate=1, test=1)),
                agent=dict(
                    target=dict(max_turns=1, max_tokens=256),
                    worker=dict(execution="process"),
                ),
                loop=dict(budget=dict(token_limit=1 if fault == "budget" else 500000)),
            )
        )
    )
    write_single_config(config, yaml.safe_load(config.read_text()))
    with provider(transform=transform) as (llm, recorded):
        requests = recorded
        for key, value in dict(
            OPENAI_API_KEY=llm["api_key"],
            OPENAI_BASE_URL=llm["base_url"],
            MODEL_NAME="target-test",
            WORKER_MODEL_NAME="worker-test",
        ).items():
            monkeypatch.setenv(key, value)
        result, code = execute(tmp_path / "run", config=config, offline=True)
    report = read_report(tmp_path / "run/run")
    assert not any(e["split"] == "test" for e in report["evaluations"])
    if fault == "budget":
        assert result["reason"] == "budget_exhausted" and len(requests) == 1
        assert (
            report["selected_version"] is None
        )  # Budget stopped before a valid Gate baseline existed.
    else:
        assert report["selected_version"] == report["root_id"]
        event = report["attempts"][0]["terminal"]["event"]
        assert event["status"] == ("no_change" if fault == "empty" else "failed")
        if fault == "empty":
            assert code == 0
            assert sum(request["model"] == "worker-test" for request in requests) == 1
