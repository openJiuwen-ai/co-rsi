# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Real managed processes and public Recipe assembly with a fake local Worker."""

import io
import json
from contextlib import redirect_stderr, redirect_stdout

import pytest
import yaml

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from corsi.substrate.reporting import read_report
from tests.support.rrsi import recipe


def test_cli_yaml_init_run_audit_and_report(tmp_path):
    from corsi.cli import main

    value = recipe(tmp_path, attempts=2)
    path = tmp_path / "recipe.yaml"
    path.write_text(yaml.safe_dump(value))
    directory = tmp_path / "run"

    def command(*args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main([*args, "--format", "json"])
        assert code == 0, out.getvalue() + err.getvalue()
        return json.loads(out.getvalue())

    command("prepare", "--recipe", str(path), "--output", str(directory))
    first = command("run", "--resume", "--output", str(directory), "--audit-final")
    assert first["search"]["completed_rounds"] == 1
    assert first["final_audit"]["complete"]
    assert first["final_audit"]["metrics"]["score"] == 0.8
    calls = (tmp_path / "worker.jsonl").read_text()
    report = command("report", "--output", str(directory))
    assert report["selected_version"] == first["selected_version"]
    assert report["search"]["incumbent_measurement"]["score"] == 0.8
    assert command("run", "--resume", "--output", str(directory), "--audit-final") == first
    assert (tmp_path / "worker.jsonl").read_text() == calls


def test_round_winner_final_incumbent_and_actual_usage(tmp_path):
    resolved = normalize_recipe(recipe(tmp_path), base_dir=tmp_path)
    directory = tmp_path / "run"
    with create_run(resolved, run_dir=directory) as run:
        result = run.run()
        kernel = run._kernel
        assert result["reason"] == "attempt_limit"
        assert result["search"]["trajectory"] == [0.5, 0.8, 0.795]
        assert result["search"]["best_score"] == 0.8
        assert result["selected_version"] != result["search"]["best_version"]
        assert result["selected_version"] == result["search"]["incumbent_id"]
        assert len(result["versions"]) == 3
        for t in range(2):
            decision = kernel.journal.get(f"rrsi:round-{t}:decision")
            parents = {e["result"]["parent"] for e in decision["outcomes"]}
            assert parents == {decision["parent_id"]}
        first = kernel.archive.get("attempt-0:terminal")["event"]
        assert first["status"] == "rejected_gate" and "round_rank_not_selected" in first["reason"]
        assert kernel.archive.get("attempt-1:terminal")["event"]["status"] == "promoted"
        before = (tmp_path / "worker.jsonl").read_text()
        assert len(before.splitlines()) == 8  # four proposals and four critics
        assert "private/answer" not in before and '"split": "test"' not in before
        # Unmetered deterministic grading is explicitly incomplete upstream.
        assert result["usage"]["incomplete_usage"] == 9
        assert kernel.meter.summary(purpose="target_usage")["incomplete_usage"] == 0
        assert kernel.meter.summary(purpose="worker_usage")["incomplete_usage"] == 0
        assert run.run() == result
        assert (tmp_path / "worker.jsonl").read_text() == before
    report = read_report(directory)
    assert report["search"]["completed_rounds"] == 2
    with resume_run(directory) as run:
        assert run.run() == result
    assert (tmp_path / "worker.jsonl").read_text() == before


def test_critic_failure_happens_before_candidate_val(tmp_path):
    resolved = normalize_recipe(recipe(tmp_path, attempts=2, fail_critic=True), base_dir=tmp_path)
    with create_run(resolved, run_dir=tmp_path / "run") as run:
        result = run.run()
        assert result["selected_version"] == run.root_id
        assert not run._kernel.archive.query(kind="attempt_finished", status="promoted")
        assert not run._kernel.archive.evaluation("attempt-0:candidate-val")
        assert result["usage"]["incomplete_usage"] > 0
        assert result["reason"] == "attempt_limit"


def test_unknown_worker_usage_rejects_candidates_without_budget_stop(tmp_path):
    resolved = normalize_recipe(recipe(tmp_path, attempts=2, incomplete=True), base_dir=tmp_path)
    with create_run(resolved, run_dir=tmp_path / "run") as run:
        result = run.run()
        assert result["search"]["completed_rounds"] == 1
        assert result["selected_version"] == run.root_id
        assert len((tmp_path / "worker.jsonl").read_text().splitlines()) == 2
        assert result["usage"]["incomplete_usage"] > 0


def test_calibration_reuses_only_unchanged_baseline_and_does_not_call_worker(tmp_path):
    value = recipe(tmp_path, attempts=2)
    value["orchestrator"]["config"].update(noise_band=None, calibration_repeats=3)
    with create_run(normalize_recipe(value, base_dir=tmp_path), run_dir=tmp_path / "run") as run:
        result = run.run()
        calibration = result["search"]["calibration"]
        assert calibration["delta"] == 0
        for eid in calibration["evaluation_ids"]:
            assert (
                run._kernel.archive.evaluation(eid)["event"]["snapshot"]["snapshot_id"]
                == run.root_id
            )
    assert len((tmp_path / "worker.jsonl").read_text().splitlines()) == 4


@pytest.mark.parametrize("interrupt", [False, True])
def test_critic_rejection_feedback_survives_into_next_round(tmp_path, interrupt):
    value = recipe(tmp_path, reject_critic=True)
    value["orchestrator"]["config"]["stall_window"] = 1
    resolved = normalize_recipe(value, base_dir=tmp_path)
    directory = tmp_path / "run"

    class Interrupted(BaseException):
        pass

    def stop(point):
        if point == "rrsi:round:saved":
            raise Interrupted()

    with create_run(resolved, run_dir=directory) as run:
        if interrupt:
            run._kernel.checkpoint = stop
            with pytest.raises(Interrupted):
                run.run()
        else:
            result = run.run()
    if interrupt:
        with resume_run(directory) as run:
            result = run.run()
    assert result["reason"] == "attempt_limit"
    assert result["search"]["completed_rounds"] == 2
    assert len(result["versions"]) == 1
    assert result["usage"]["incomplete_usage"] == 5  # baseline + four Train grades
    messages = [json.loads(line) for line in (tmp_path / "worker.jsonl").read_text().splitlines()]
    assert len(messages) == 8
    payloads = [json.loads(message[1]["content"]) for message in messages]
    later = [p for p in payloads if p.get("evolution", {}).get("round") == 1]
    assert len(later) == 2
    for payload in later:
        feedback = payload["evolution"]
        assert feedback["untried"] == ["prompt"]  # screening is not a measurement
        assert feedback["winning_components"] == []
        assert len(feedback["recent_edits"]) == 2
        for edit in feedback["recent_edits"]:
            assert edit["hypothesis"] == "one fixture procedure"
            assert edit["component"] == "prompt" and edit["won"] is False
            assert edit["delta_score"] is None and edit["delta_cost"] is None
            assert edit["rejection"]["stage"] == "filter"
            assert edit["rejection"]["reason"] == "fixture: task-specific mechanism is unsupported"
        assert "private/answer" not in json.dumps(payload)


def test_zero_cost_candidate_does_not_poison_following_rounds(tmp_path):
    resolved = normalize_recipe(recipe(tmp_path, zero_cost_candidate=True), base_dir=tmp_path)
    with create_run(resolved, run_dir=tmp_path / "run") as run:
        result = run.run()
        kernel = run._kernel
        assert result["reason"] == "attempt_limit"
        assert result["search"]["trajectory"] == [0.5, 0.6, 0.795]
        assert result["search"]["incumbent_measurement"]["cost"] == 70
        rejected = kernel.archive.get("attempt-0:terminal")["event"]
        assert rejected["status"] == "rejected_gate"
        assert json.loads(rejected["reason"])["reason"] == "nonpositive_candidate_cost"
        report = kernel.archive.evaluation("attempt-0:candidate-val")["event"]
        assert report["metrics"]["tokens"] == 0
        assert report["metadata"]["complete"] is True
        terminals = kernel.archive.query(kind="attempt_finished")
        assert not any(r["event"]["status"] == "failed" for r in terminals)
        assert result["usage"]["incomplete_usage"] == 9  # deterministic grades


def test_rrsi_with_observable_binary_keeps_resource_and_delivers_text_proposals(tmp_path):
    value = recipe(tmp_path, attempts=2)
    resource = b"\xff\xfe\x00binary reference"
    (tmp_path / "seed/reference.bin").write_bytes(resource)
    value["scope"]["readonly"] = ["reference.bin"]
    directory = tmp_path / "run"
    with create_run(normalize_recipe(value, base_dir=tmp_path), run_dir=directory) as run:
        result = run.run()
        assert result["search"]["trajectory"] == [0.5, 0.8]
        assert not run._kernel.archive.query(kind="attempt_finished", status="failed")
        for version in result["versions"]:
            assert run._kernel.snapshots.load(version).files["reference.bin"].content == resource
    messages = [json.loads(line) for line in (tmp_path / "worker.jsonl").read_text().splitlines()]
    proposals = [
        json.loads(message[1]["content"])
        for message in messages
        if "evolution" in json.loads(message[1]["content"])
    ]
    assert len(proposals) == 2
    for payload in proposals:
        assert next(f for f in payload["files"] if f["path"] == "reference.bin") == dict(
            path="reference.bin", access="readonly", omitted="not UTF-8"
        )
