# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json

import pytest
import yaml

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from corsi.substrate.reporting import read_report
from tests.support.paths import PROJECT


@pytest.fixture
def gepa_config(recipe_config, tmp_path):
    config = recipe_config
    overlay = yaml.safe_load((PROJECT / "library/recipes/gepa.yaml").read_text())
    config["orchestrator"] = overlay["orchestrator"]
    config["orchestrator"]["config"] = dict(overlay["orchestrator"]["config"], max_metric_calls=14)
    config["loop"].update(overlay["loop"])
    seed = tmp_path / "seed/prompts/system.md"
    seed.parent.mkdir(parents=True)
    seed.write_text("root")
    config["target"]["include"] = ["prompts/system.md"]
    config["scope"]["editable"] = ["prompts/system.md"]
    config["target"]["adapter"] = dict(module="tests.support.gepa_search", name="Target")
    config["evaluation"]["benchmark"]["module"] = "tests.support.gepa_search"
    config["worker"]["client"] = dict(module="tests.support.gepa_search", name="Model")
    return config


@pytest.mark.usefixtures("local_component_checks")
@pytest.mark.parametrize(
    "boundary",
    [
        "optimize:saved",
        "probe:saved",
        "filter:committed",
        "gate:committed",
    ],
)
def test_gepa_keeps_specialists_and_promotes_only_at_end(gepa_config, tmp_path, boundary):
    config = gepa_config
    directory = tmp_path / "run"

    def checkpoint(label):
        if label == boundary:
            raise RuntimeError("interrupt population")

    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=directory) as run:
        run._kernel.checkpoint = checkpoint
        with pytest.raises(RuntimeError, match="interrupt population"):
            run.run()
        assert run._kernel.archive.accepted_versions() == []
        guard_timing = run._kernel.journal.get("attempt-0:filter:deadline")
        if boundary == "gate:committed":
            assert run._kernel.journal.get("attempt-0:filter") is not None
            assert run._kernel.journal.get("attempt-0:gate") is not None
        if boundary == "filter:committed":
            assert run._kernel.journal.get("attempt-0:gate") is None
            assert "gate" not in run.candidates()[1]["stages"]
        if boundary == "probe:saved":
            assert run._kernel.journal.get("attempt-0:filter") is None
            assert len((directory / "target-calls.jsonl").read_text().splitlines()) == 4
    with resume_run(directory) as run:
        result = run.run()
        nodes = run.candidates()[1:]
        assert [n["status"] for n in nodes] == [
            "admitted",
            "rejected_filter",
            "admitted",
            "no_change",
            "no_change",
        ]
        assert [n["reason"] for n in nodes[3:]] == ["perfect_minibatch"] * 2
        assert result["reason"] == "metric_budget"
        assert nodes[2]["parent_snapshot_id"] == nodes[0]["snapshot_id"]
        assert [p["score"] for p in result["population"]] == [0.5, 0.4, 1]
        assert result["selected_version"] == nodes[2]["snapshot_id"]
        assert result["metric_calls"] == 14
        assert run._kernel.config["effective_max_metric_calls"] == 14
        assert len(run._kernel.archive.accepted_versions()) == 1
        assert len(run.candidates(scope="successful")) == 1
        assert run.version_state()["current_version"] == result["selected_version"]
        assert run.version_state()["selected_version"] == result["selected_version"]
        if guard_timing is not None:
            assert run._kernel.journal.get("attempt-0:filter:deadline") == guard_timing
        probes = [
            e for e in read_report(directory)["evaluations"] if ":probe:" in e["evaluation_id"]
        ]
        assert len(probes) == 3
        for node, probe in zip(nodes[:3], probes, strict=True):
            assert probe["snapshot_id"] == node["snapshot_id"]
            assert probe["split"] == "train" and probe["complete"]
            assert node["stages"]["filter"]
    messages = (tmp_path / "model.jsonl").read_text().splitlines()
    assert len(messages) == 6
    assert len((directory / "target-calls.jsonl").read_text().splitlines()) == 14
    for line in messages:
        assert '"g0"' not in json.loads(line)[1]["content"]
    first = json.loads(json.loads(messages[0])[1]["content"])
    assert "input" in json.loads(first["rollout"]["evidence"])[0]
    with resume_run(directory) as run:
        assert run.run() == result
    assert (tmp_path / "model.jsonl").read_text().splitlines() == messages


@pytest.mark.usefixtures("local_component_checks")
@pytest.mark.parametrize("stop", ["budget_exhausted", "cancelled"])
def test_nested_probe_stop_preserves_usage_without_formal_gate(gepa_config, tmp_path, stop):
    cancelled = False
    if stop == "budget_exhausted":
        gepa_config["target"]["adapter"] = dict(
            module="tests.support.filter_probe", name="MeteredProbeTarget"
        )
        gepa_config["loop"]["budget"] = dict(token_limit=100)

    def checkpoint(label):
        nonlocal cancelled
        if stop == "cancelled" and label == "probe:saved":
            cancelled = True

    directory = tmp_path / "run"
    with create_run(
        normalize_recipe(gepa_config, base_dir=tmp_path),
        run_dir=directory,
        cancelled=lambda: cancelled,
    ) as run:
        run._kernel.checkpoint = checkpoint
        result = run.run()
        assert result["reason"] == stop
        assert result["selected_version"] == run.root_id
        assert not run.candidates(status="rejected_filter")
        assert run._kernel.journal.get("attempt-0:gate") is None
        assert [v["snapshot_id"] for v in run._kernel.archive.accepted_versions()] == [run.root_id]
        if stop == "budget_exhausted":
            assert result["usage"]["known_tokens"] == 130
            assert run._kernel.meter.summary(purpose="target_usage")["known_tokens"] == 70
    assert len((directory / "target-calls.jsonl").read_text().splitlines()) == 4
    assert len((tmp_path / "model.jsonl").read_text().splitlines()) == 2


@pytest.mark.usefixtures("local_component_checks")
def test_gepa_algorithm_threshold_checks_only_at_round_start(gepa_config, tmp_path):
    gepa_config["orchestrator"]["config"]["max_metric_calls"] = 4
    directory = tmp_path / "run"
    with create_run(normalize_recipe(gepa_config, base_dir=tmp_path), run_dir=directory) as run:
        result = run.run()
        assert len(result["attempts"]) == 1
        assert result["reason"] == "metric_budget"
        assert result["metric_calls"] == 6
        assert run._kernel.journal.get("attempt-0:gate") is not None
        assert len(result["population"]) == 2
        audit = run.audit(result["selected_version"])
        assert audit["complete"] and audit["split"] == "test"
    target_calls = (directory / "target-calls.jsonl").read_text()
    with resume_run(directory) as run:
        assert run.run() == result
        assert run.audit(result["selected_version"]) == audit
    assert (directory / "target-calls.jsonl").read_text() == target_calls


@pytest.mark.usefixtures("local_component_checks")
def test_gepa_duplicate_final_instruction_skips_probe(gepa_config, tmp_path):
    gepa_config["orchestrator"]["config"]["max_iterations"] = 1
    gepa_config["worker"]["client"]["name"] = "DuplicateModel"
    directory = tmp_path / "run"
    with create_run(normalize_recipe(gepa_config, base_dir=tmp_path), run_dir=directory) as run:
        result = run.run()
        node = run.candidates()[1]
        assert node["reason"] == "duplicate_instruction"
        assert node["status"] == "rejected_filter"
        assert node["parent_snapshot_id"] == run.root_id
        assert "filter" in node["stages"]
        assert result["metric_calls"] == 3
    assert not any(":probe:" in r["evaluation_id"] for r in read_report(directory)["evaluations"])


@pytest.mark.usefixtures("local_component_checks")
@pytest.mark.parametrize("changed", ["candidate_dedup.py", "jiuwenswarm/__init__.py"])
def test_resume_reuses_filter_across_source_changes(gepa_config, tmp_path, monkeypatch, changed):
    from pathlib import Path

    gepa_config["orchestrator"]["config"]["max_iterations"] = 1
    if changed.startswith("jiuwenswarm/"):
        gepa_config["orchestrator"]["operators"]["filter"] = {
            "module": "library.operators.filter.jiuwenswarm_guard",
            "name": "JiuwenResourceGuard",
        }
        gepa_config["target"]["include"].append("agent.yaml")
        gepa_config["scope"]["readonly"] = ["agent.yaml"]
        (tmp_path / "seed/agent.yaml").write_text(
            "mode: agent.work.normal\ntools: []\nskills: []\n"
        )
    directory = tmp_path / "run"
    with create_run(normalize_recipe(gepa_config, base_dir=tmp_path), run_dir=directory) as run:

        def interrupt(label):
            if label == "filter:committed":
                raise RuntimeError("interrupt after screening")

        run._kernel.checkpoint = interrupt
        with pytest.raises(RuntimeError, match="interrupt after screening"):
            run.run()
    calls = (directory / "target-calls.jsonl").read_text().splitlines()
    read = Path.read_bytes

    def changed_source(filename):
        suffix = "/" + filename
        return lambda path: (
            read(path) + (b"\n# changed source\n" if path.as_posix().endswith(suffix) else b"")
        )

    with monkeypatch.context() as patch:
        patch.setattr(Path, "read_bytes", changed_source(changed))
        with resume_run(directory) as run:
            result = run.run()
            assert result["reason"] == "attempt_limit"
    after = (directory / "target-calls.jsonl").read_text().splitlines()
    assert after[: len(calls)] == calls
    assert len(after) == len(calls) + 2  # Only the formal candidate validation remains.


@pytest.mark.usefixtures("local_component_checks")
def test_native_worker_child_failure_is_archived_and_never_reaches_optimize(gepa_config, tmp_path):
    gepa_config["orchestrator"]["config"]["max_iterations"] = 1
    gepa_config["worker"]["client"]["name"] = "FailedNativeReceiptModel"
    directory = tmp_path / "run"
    with create_run(normalize_recipe(gepa_config, base_dir=tmp_path), run_dir=directory) as run:
        result = run.run()
        assert result["selected_version"] == run.root_id
        event = run._kernel.archive.get("attempt-0:terminal")["event"]
        assert event["status"] == "failed" and "native child failed" in event["reason"]
        assert run._kernel.journal.get("call:attempt-0:optimize:identity") is None
    receipts = list(directory.glob("executions/*/artifacts/diagnosis-response.json"))
    errors = list(directory.glob("executions/*/artifacts/diagnosis-error.json"))
    assert len(receipts) == len(errors) == 1
    assert json.loads(receipts[0].read_text())["records"] == [{"error": "native child failed"}]
    assert (
        json.loads(errors[0].read_text())["reason"] == "Resource Worker failed: native child failed"
    )
