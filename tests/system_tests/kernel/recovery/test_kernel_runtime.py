# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Persistent six-stage execution and recovery after real process crashes."""

import hashlib
import json
import os
import subprocess
import sys
import time

import pytest

from corsi.kernel.execution.supervisor import ExecutionUncertain
from tests.unit_tests.kernel.runtime_scenarios import make_kernel


def launch(directory, **options):
    return subprocess.Popen(
        [sys.executable, "-m", "tests.unit_tests.kernel.runtime_scenarios", str(directory), json.dumps(options)],
        env=dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path)),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def wait_for(predicate, timeout=10):
    until = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() >= until:
            pytest.fail("Timed out waiting for process evidence")
        time.sleep(0.02)


@pytest.mark.parametrize(
    "point",
    [
        "diagnose:started",
        "diagnose:committed",
    ],
)
def test_crash_boundaries_resume_without_repeating_results(tmp_path, point):
    process = launch(tmp_path, crash=point)
    stdout, stderr = process.communicate(timeout=25)
    assert process.returncode == 77, (stdout, stderr)
    kernel, root = make_kernel(tmp_path)
    result = kernel.run(root)
    assert len(result["versions"]) == 2
    calls = (tmp_path / "ops.log").read_text().splitlines()
    for stage in ("select", "rollout", "diagnose", "optimize", "filter", "gate"):
        assert calls.count(stage) == 1
    starts = [r for r in kernel.archive.history() if r["event"]["kind"] == "attempt_started"]
    assert len(starts) == 1
    assert len(kernel.archive.query(attempt_id="attempt-0", kind="stage_result")) == 6
    if point == "diagnose:started":
        assert kernel.journal.get("attempt-0:diagnose:start:1") is not None


def test_scheduler_death_resumes_stage_publication_then_promotion(tmp_path):
    calls = tmp_path / "ops.log"
    saved = {}
    for point, calls_so_far in (
        ("diagnose:result", ["select", "rollout", "diagnose"]),
        ("diagnose:saved", ["select", "rollout", "diagnose"]),
        ("optimize:result", ["select", "rollout", "diagnose", "optimize"]),
        ("optimize:saved", ["select", "rollout", "diagnose", "optimize"]),
        ("promotion:committed", ["select", "rollout", "diagnose", "optimize", "filter", "gate"]),
    ):
        process = launch(tmp_path, crash=point)
        stdout, stderr = process.communicate(timeout=25)
        assert process.returncode == 77, (point, stdout, stderr)
        kernel, root = make_kernel(tmp_path)
        journal, archive = kernel.journal, kernel.archive
        assert {key: journal.get(key) for key in saved} == saved
        assert calls.read_text().splitlines() == calls_so_far
        assert journal.get("run:finished") is None

        stage, boundary = point.split(":")
        if stage == "promotion":
            terminal = archive.get("attempt-0:terminal")
            assert terminal["event"]["status"] == "promoted"
            continue

        key = f"attempt-0:{stage}"
        execution = f"{key}:execution:0"
        assert journal.get(execution)["status"] == "completed"
        assert archive.get(f"{key}:stage-result") is None
        if boundary == "result":
            assert journal.get(key) is None
        else:
            saved[key] = journal.get(key)
            assert saved[key] is not None
        saved[execution] = journal.get(execution)

    kernel, root = make_kernel(tmp_path)
    before = calls.read_bytes()
    result = kernel.run(root)
    assert result["versions"] == [root.snapshot_id, terminal["event"]["candidate"]["snapshot_id"]]
    assert kernel.archive.get("attempt-0:terminal") == terminal
    assert len(kernel.archive.query(kind="attempt_started")) == 1
    assert len(kernel.archive.query(attempt_id="attempt-0", kind="stage_result")) == 6
    assert calls.read_bytes() == before


@pytest.mark.usefixtures("direct_evaluation")
def test_rollout_reuse_preserves_original_ownership(tmp_path):
    kernel, root = make_kernel(tmp_path, mode="reuse", max_attempts=2)
    kernel.run(root)
    assert (tmp_path / "eval.log").read_text().count("execute:train") == 1
    assert kernel.journal.get("attempt-1:rollout-reference")["evaluation_id"] == "attempt-0:train"
    assert kernel.archive.evaluation("attempt-0:train")["event"]["attempt_id"] == "attempt-0"


def test_run_lock_and_scheduler_death_use_fresh_mutation_workspace(tmp_path):
    process = launch(tmp_path, mode="interrupt_optimize")
    try:
        wait_for(lambda: (tmp_path / "ops.log.ready").exists())
        kernel, root = make_kernel(tmp_path, mode="interrupt_optimize")
        assert kernel.run(root)["status"] == "running"
        process.kill()
        process.communicate(timeout=5)

        def stopped():
            try:
                return kernel.executor.recover("run:attempt-0:optimize:0") is not None
            except ExecutionUncertain:
                return False

        wait_for(stopped)
        result = kernel.run(root)
        assert len(result["versions"]) == 2
        assert (tmp_path / "ops.log").read_text().count("optimize") == 2
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=5)


def test_actual_process_death_resumes_evaluation(tmp_path):
    run_dir = tmp_path / "run"
    evaluation_key = hashlib.sha256(repr(("run", "baseline")).encode()).hexdigest()
    directory = run_dir / "evaluations" / evaluation_key
    log = tmp_path / "eval.log"

    def facts():
        return [path.read_bytes() for path in sorted(directory.glob("*.json"), key=lambda p: int(p.stem))]

    saved = []
    for boundary, target_calls in (
        ("call", ["execute:val"]),
        ("item", ["execute:val", "grade:val"]),
        ("report", ["execute:val", "grade:val"]),
    ):
        process = launch(tmp_path, eval_crash=boundary)
        stdout, stderr = process.communicate(timeout=10)
        assert process.returncode == 78, (boundary, stdout, stderr)
        current = facts()
        assert current[: len(saved)] == saved
        assert json.loads(current[-1])["kind"] == boundary
        assert log.read_text().splitlines() == target_calls
        kernel, _ = make_kernel(tmp_path)
        assert kernel.archive.evaluation("baseline") is None
        saved = current

    kernel, root = make_kernel(tmp_path)
    assert len(kernel.run(root)["versions"]) == 2
    assert kernel.archive.evaluation("baseline") is not None
    assert facts() == saved
    calls = log.read_text()
    assert calls.count("execute:val") == 3 and calls.count("grade:val") == 3


def test_restart_does_not_reset_stage_allowance(tmp_path):
    for _ in range(3):
        process = launch(tmp_path, crash="diagnose:started")
        stdout, stderr = process.communicate(timeout=10)
        assert process.returncode == 77, (stdout, stderr)
    kernel, root = make_kernel(tmp_path)
    assert kernel.run(root)["versions"] == [root.snapshot_id]
    assert "diagnose" not in (tmp_path / "ops.log").read_text()
    assert kernel.archive.get("attempt-0:terminal")["event"]["stage"] == "diagnose"


def test_run_deadline_includes_downtime_and_preserves_baseline(tmp_path, monkeypatch):
    process = launch(tmp_path, crash="select:started", total_timeout=30)
    stdout, stderr = process.communicate(timeout=40)
    assert process.returncode == 77, (stdout, stderr)
    kernel, root = make_kernel(tmp_path, total_timeout=30)
    deadline = kernel.journal.get("run")["deadline"]
    from types import SimpleNamespace

    from corsi.kernel import runtime

    # The scheduler really died; advance only its wall clock to model downtime.
    monkeypatch.setattr(runtime, "time", SimpleNamespace(time=lambda: deadline + 0.05))
    result = kernel.run(root)
    assert result["reason"] == "deadline" and result["versions"] == [root.snapshot_id]
    assert not (tmp_path / "ops.log").exists()
    assert kernel.journal.get("run")["deadline"] == deadline
    assert kernel.audit(root.snapshot_id)["complete"]
    assert kernel.journal.get("run:finished")["reason"] == "deadline"


@pytest.mark.usefixtures("direct_evaluation")
def test_stage_index_write_failure_resumes_without_reexecution(tmp_path, monkeypatch):
    saved = None
    for committed in (False, True):
        kernel, root = make_kernel(tmp_path)
        append = kernel.archive.append

        def fail(event, *, committed=committed, append=append):
            if event["kind"] == "stage_result" and event["stage"] == "optimize":
                if committed:
                    append(event)
                raise OSError("stage index unavailable")
            return append(event)

        with monkeypatch.context() as patch:
            patch.setattr(kernel.archive, "append", fail)
            with pytest.raises(OSError, match="stage index"):
                kernel.run(root)
        result = kernel.journal.get("attempt-0:optimize")
        assert result is not None
        if committed:
            assert result == saved
        saved = result
        assert kernel.archive.query(stage="filter") == []
        assert len(kernel.archive.query(attempt_id="attempt-0", stage="optimize")) == int(committed)
        assert (tmp_path / "ops.log").read_text().splitlines().count("optimize") == 1

    kernel, root = make_kernel(tmp_path)
    assert len(kernel.run(root)["versions"]) == 2
    assert kernel.journal.get("attempt-0:optimize") == saved
    assert len(kernel.archive.query(attempt_id="attempt-0", stage="optimize")) == 1
    assert (tmp_path / "ops.log").read_text().splitlines().count("optimize") == 1


def test_restart_restores_all_known_usage_before_new_work(tmp_path):
    process = launch(tmp_path, crash="select:committed", token_limit=7)
    stdout, stderr = process.communicate(timeout=10)
    assert process.returncode == 77, (stdout, stderr)
    kernel, root = make_kernel(tmp_path, token_limit=7)
    result = kernel.run(root)
    assert result["reason"] == "budget_exhausted" and result["usage"]["known_tokens"] == 10
    assert result["versions"] == [root.snapshot_id]
    assert (tmp_path / "eval.log").read_text().count("execute:") == 2
    assert "optimize" not in (tmp_path / "ops.log").read_text()
    assert kernel.run(root)["usage"] == result["usage"]


def test_logical_stage_deadline_survives_scheduler_crash(tmp_path, monkeypatch):
    options = dict(stage_overrides={"diagnose": {"timeout": 3}})
    process = launch(tmp_path, crash="diagnose:started", **options)
    stdout, stderr = process.communicate(timeout=25)
    assert process.returncode == 77, (stdout, stderr)
    kernel, root = make_kernel(tmp_path, **options)
    timing = kernel.journal.get("attempt-0:diagnose:deadline")
    from types import SimpleNamespace

    from corsi.kernel import runtime

    monkeypatch.setattr(runtime, "time", SimpleNamespace(time=lambda: timing["deadline"] + 0.05))
    result = kernel.run(root)
    assert result["versions"] == [root.snapshot_id]
    assert kernel.journal.get("attempt-0:diagnose:deadline") == timing
    assert kernel.journal.get("attempt-0:diagnose:start:1") is None
    assert "diagnose" not in (tmp_path / "ops.log").read_text()
