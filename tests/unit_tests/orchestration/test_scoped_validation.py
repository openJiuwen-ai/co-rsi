# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Persisted validation identities at composite stage boundaries."""

import pytest

from corsi.orchestration.runtime import OrchestrationRuntime, ScopedRuntime
from tests.unit_tests.kernel.runtime_scenarios import make_kernel


def test_scoped_baseline_reference_preserves_evaluation_identity(tmp_path):
    kernel, root = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    runtime.evaluate("baseline", root.snapshot_id, "val")
    stage = ScopedRuntime(runtime, stage_id="model", phase="model", cycle_index=0,
                          base_attempt=0, stage_max_attempts=1)

    report = stage.evaluate("baseline", root.snapshot_id, "val")
    assert report["evaluation_id"] == "baseline"
    assert stage.evaluate("baseline", root.snapshot_id, "val") == report
    with pytest.raises(ValueError, match="identity conflicts"):
        stage.evaluate("baseline", "another-snapshot", "val")
    with pytest.raises(ValueError, match="identity conflicts"):
        stage.evaluate("baseline", root.snapshot_id, "val", task_ids=["val"])


def test_scoped_baseline_keeps_preexisting_evaluation_on_resume(tmp_path):
    kernel, root = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    runtime.evaluate("baseline", root.snapshot_id, "val")
    legacy_key = "c0:model:baseline"
    original = runtime.evaluate(legacy_key, root.snapshot_id, "val")
    stage = ScopedRuntime(runtime, stage_id="model", phase="model", cycle_index=0,
                          base_attempt=0, stage_max_attempts=1)
    assert stage.evaluate("baseline", root.snapshot_id, "val") == original
    assert runtime.load_record(f"{legacy_key}-reference") is None


def test_experience_reads_scoped_gate_parent_from_its_recorded_reference(tmp_path):
    from corsi.kernel.state.experience import evidence_for
    from corsi.substrate.storage.snapshot_store import FileState, build_snapshot

    kernel, root = make_kernel(tmp_path)
    child = kernel.snapshots.save(build_snapshot({"main.py": FileState(b"x = 1\n")}))
    runtime = OrchestrationRuntime(kernel)
    runtime.evaluate("baseline", root.snapshot_id, "val")
    stage = ScopedRuntime(runtime, stage_id="model", phase="model", cycle_index=0,
                          base_attempt=0, stage_max_attempts=1)
    stage.start("attempt-0")
    child_report, parent_report = stage.gate_reports(
        "attempt-0", root.snapshot_id, child.snapshot_id,
    )
    event = dict(attempt_id=child_report["attempt_id"], status="rejected_gate",
                 parent=kernel.snapshot_reference(root.snapshot_id),
                 candidate=kernel.snapshot_reference(child.snapshot_id))
    evidence = evidence_for(kernel, event)
    assert [row["evaluation_id"] for row in evidence.evaluations] == [
        parent_report["evaluation_id"], child_report["evaluation_id"],
    ]
    assert parent_report["evaluation_id"] == "baseline"
