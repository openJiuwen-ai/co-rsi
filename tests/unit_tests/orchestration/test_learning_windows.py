# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Managed call delivery and activation across independent runtime instances."""

import pytest

from corsi.contracts.models import OperatorContext, TrainTask
from corsi.orchestration.runtime import OrchestrationRuntime
from tests.unit_tests.kernel.runtime_scenarios import make_kernel


def test_resume_delivered_diagnosis_and_activated_update(tmp_path):
    attempt = "learning"
    diagnosis_key = f"{attempt}:diagnose"
    optimize_key = f"{attempt}:optimize"
    activation_key = f"{attempt}:activate"

    def interrupted(label):
        if label == "call:committed" and kernel.journal.get(f"call:{diagnosis_key}:terminal"):
            raise InterruptedError("diagnosis committed before delivery")

    kernel, root = make_kernel(tmp_path, checkpoint=interrupted)
    parent = root.snapshot_id
    kernel.journal.event("root", "snapshot_recorded", snapshot=kernel.snapshot_reference(parent))
    ops_log = tmp_path / "ops.log"
    target_log = tmp_path / "eval.log"

    def learn(runtime):
        runtime.start(attempt, parent=parent)
        ctx = OperatorContext(call_id=attempt)
        common = dict(attempt=attempt, parent=parent, ctx=ctx)
        ops = runtime.operators
        report = runtime.call(
            ops.rollout,
            key=f"{attempt}:rollout",
            stage_input=dict(common, tasks=(TrainTask("train", "{}"),), cached=()),
        )
        diagnosis = runtime.call(
            ops.diagnose,
            key=diagnosis_key,
            stage_input=dict(common, report=report),
        )
        mutation = runtime.call(
            ops.optimize,
            key=optimize_key,
            stage_input=dict(common, diagnosis=diagnosis, history=()),
        )
        candidate = mutation["snapshot_id"]
        runtime.record_candidate(attempt, parent, mutation, report)
        decision = runtime.call(
            ops.filter,
            key=f"{attempt}:filter",
            stage_input=dict(common, mutation=mutation, report=report, history=()),
        )
        assert decision.accepted
        runtime.retain_update(attempt, parent, candidate, "Learning update")
        runtime.activate(candidate, key=activation_key)
        runtime.checkpoint("learning:activated")
        return candidate

    runtime = OrchestrationRuntime(kernel)
    with pytest.raises(InterruptedError, match="diagnosis committed before delivery"):
        learn(runtime)
    diagnosis = kernel.journal.get(f"call:{diagnosis_key}:terminal")
    assert diagnosis["status"] == "completed"
    assert kernel.journal.get(f"call:{optimize_key}:identity") is None
    assert kernel.archive.get(activation_key) is None
    assert runtime.version_state()["current_version"] == parent
    assert runtime.version_state()["selected_version"] is None
    assert ops_log.read_text().splitlines() == ["rollout", "diagnose"]
    targets = target_log.read_bytes()
    assert targets.splitlines() == [b"execute:train", b"grade:train"]

    def after_activation(label):
        if label == "learning:activated":
            raise InterruptedError("update activated before selection")

    kernel, _ = make_kernel(tmp_path, checkpoint=after_activation)
    runtime = OrchestrationRuntime(kernel)
    with pytest.raises(InterruptedError, match="update activated before selection"):
        learn(runtime)
    assert kernel.journal.get(f"call:{diagnosis_key}:terminal") == diagnosis
    assert kernel.archive.get(f"reused:{diagnosis_key}") is not None
    assert kernel.journal.get(f"call:{optimize_key}:terminal")["status"] == "completed"
    assert ops_log.read_text().splitlines() == ["rollout", "diagnose", "optimize", "filter"]
    assert target_log.read_bytes() == targets
    activated = kernel.archive.get(activation_key)
    candidate = activated["event"]["snapshot"]["snapshot_id"]
    assert kernel.snapshots.load(candidate).parent_id == parent
    assert runtime.version_state()["current_version"] == candidate
    assert runtime.version_state()["selected_version"] is None

    calls = ops_log.read_bytes()
    kernel, _ = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    assert runtime.version_state()["current_version"] == candidate
    assert runtime.version_state()["selected_version"] is None
    assert learn(runtime) == candidate
    assert kernel.archive.get(activation_key) == activated
    runtime.promote(parent, key="select-root")
    assert runtime.version_state()["current_version"] == candidate
    assert runtime.version_state()["selected_version"] == parent
    result = runtime.finish_selected("finished", [parent], parent)
    kernel, root = make_kernel(tmp_path)
    assert kernel.run(root) == result
    assert ops_log.read_bytes() == calls
    assert target_log.read_bytes() == targets
