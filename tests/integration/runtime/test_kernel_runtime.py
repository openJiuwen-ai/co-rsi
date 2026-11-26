# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Persistent six-stage execution and recovery after real process crashes."""

import pytest

from tests.support.kernel_runtime import make_kernel


def test_complete_run_is_idempotent_and_explicit_audit(tmp_path):
    kernel, root = make_kernel(tmp_path)
    result = kernel.run(root)
    assert result["reason"] == "attempt_limit" and len(result["versions"]) == 2
    ops = (tmp_path / "ops.log").read_text().splitlines()
    assert ops == ["select", "rollout", "diagnose", "optimize", "filter", "gate"]
    stages = kernel.archive.query(attempt_id="attempt-0", kind="stage_result")
    assert [r["event"]["stage"] for r in stages] == ops
    for record in stages:
        event = record["event"]
        saved = kernel.archive.get(f"runtime:attempt-0:{event['stage']}")
        assert event["artifacts"] == saved["event"]["artifacts"]
        assert event["status"] == (
            "accepted" if event["stage"] in ("filter", "gate") else "completed"
        )
    history = kernel.archive.history()
    assert kernel.run(root) == result
    assert kernel.archive.history() == history
    assert "test" not in (tmp_path / "eval.log").read_text()
    report = kernel.audit(result["versions"][-1])
    assert report["complete"] and report["split"] == "test"
    assert kernel.audit(result["versions"][-1]) == report
    assert kernel.run(root) == result


@pytest.mark.parametrize(
    "mode,status",
    [
        ("reject", "rejected_filter"),
        ("no_change", "no_change"),
        ("scope", "failed"),
        ("retry", "failed"),
    ],
)
@pytest.mark.usefixtures("direct_evaluation")
def test_local_termination_and_finite_retry(tmp_path, mode, status):
    kernel, root = make_kernel(tmp_path, mode=mode, max_attempts=2)
    result = kernel.run(root)
    assert result["versions"] == [root.snapshot_id]
    for index in range(2):
        assert kernel.archive.get(f"attempt-{index}:terminal")["event"]["status"] == status
    calls = (tmp_path / "ops.log").read_text().splitlines()
    assert calls.count("diagnose") == (6 if mode == "retry" else 2)
    for index in range(2):
        if status == "failed":
            records = kernel.archive.query(attempt_id=f"attempt-{index}", status="failed")
            failure = next(r["event"] for r in records if r["event"]["kind"] == "stage_result")
            assert failure["stage"] == ("diagnose" if mode == "retry" else "optimize")
            assert failure["artifacts"] and failure["reason"]
        elif mode == "reject":
            record = kernel.archive.query(
                attempt_id=f"attempt-{index}", stage="filter", kind="stage_result"
            )[0]
            assert record["event"]["status"] == "rejected"


@pytest.mark.usefixtures("direct_evaluation")
def test_configuration_conflict_stops_before_new_calls(tmp_path):
    kernel, root = make_kernel(tmp_path)
    kernel.run(root)
    previous = (tmp_path / "ops.log").read_text()
    changed, root = make_kernel(tmp_path, max_attempts=2)
    with pytest.raises(ValueError, match="identity changed"):
        changed.run(root)
    assert (tmp_path / "ops.log").read_text() == previous


@pytest.mark.usefixtures("direct_evaluation")
def test_promotion_storage_failure_does_not_create_eligible_version(tmp_path, monkeypatch):
    kernel, root = make_kernel(tmp_path)
    append = kernel.archive.append

    def fail(event):
        if event["kind"] == "attempt_finished":
            raise OSError("promotion storage unavailable")
        return append(event)

    monkeypatch.setattr(kernel.archive, "append", fail)
    with pytest.raises(OSError, match="promotion storage"):
        kernel.run(root)
    assert kernel.archive.accepted_versions() == []
    monkeypatch.setattr(kernel.archive, "append", append)
    assert len(kernel.run(root)["versions"]) == 2
    assert (tmp_path / "ops.log").read_text().splitlines().count("gate") == 1
