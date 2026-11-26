# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Managed call identity and batch results through real execution."""

from corsi.contracts.models import OperatorContext
from corsi.orchestration.runtime import OrchestrationRuntime
from tests.support.kernel_runtime import make_kernel


def test_map_mutations_use_independent_workspaces_and_reuse_results(tmp_path):
    from corsi.contracts.models import DiagnosisReport

    kernel, root = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    runtime.start("attempt-0")
    item = dict(
        attempt="attempt-0",
        parent=root.snapshot_id,
        ctx=OperatorContext(call_id="attempt-0"),
        history=(),
        diagnosis=DiagnosisReport(root.snapshot_id, "Improve source"),
    )
    keys = ["attempt-0:proposal-a", "attempt-0:proposal-b"]
    outcomes = runtime.map(runtime.operators.optimize, inputs=[item, item], keys=keys)
    assert all(not result.failed for result in outcomes)
    # Identical edits have the same content identity, but execute in separate copies.
    assert outcomes[0].value["snapshot_id"] == outcomes[1].value["snapshot_id"]
    starts = [kernel.journal.get(f"{key}:start:0") for key in keys]
    assert starts[0]["workspace"]["path"] != starts[1]["workspace"]["path"]
    candidate = kernel.snapshots.load(outcomes[0].value["snapshot_id"])
    assert candidate.files["main.py"].content == root.files["main.py"].content + b"# improved\n"
    repeated = runtime.map(runtime.operators.optimize, inputs=[item, item], keys=keys)
    assert [r.value for r in repeated] == [r.value for r in outcomes]
    assert (tmp_path / "ops.log").read_text().splitlines() == ["optimize", "optimize"]


def test_three_diagnoses_keep_three_angles_in_each_result(tmp_path):
    from tests.support.kernel_runtime import spec

    kernel, root = make_kernel(tmp_path)
    kernel.operators["diagnose"] = spec("MultiAngleDiagnoser", tmp_path / "ops.log")
    runtime = OrchestrationRuntime(kernel)
    runtime.start("attempt-0")
    report = runtime.evaluate("diagnostic-input", root.snapshot_id, "train")
    item = dict(
        attempt="attempt-0",
        parent=root.snapshot_id,
        ctx=OperatorContext(call_id="attempt-0"),
        report=report,
    )
    keys = [f"attempt-0:diagnose-{i}" for i in range(3)]
    results = runtime.map(runtime.operators.diagnose, inputs=[item] * 3, keys=keys)
    assert len(results) == 3 and all(not r.failed for r in results)
    assert [len(r.value.findings) for r in results] == [3, 3, 3]
    assert all(
        f.task_ids == ("train",) and f.paths == ("main.py",)
        for result in results
        for f in result.value.findings
    )
    assert [
        r.value for r in runtime.map(runtime.operators.diagnose, inputs=[item] * 3, keys=keys)
    ] == [r.value for r in results]
    assert (tmp_path / "ops.log").read_text().splitlines() == ["diagnose"] * 3


def test_three_mutations_keep_successes_when_middle_call_fails(tmp_path):
    from corsi.contracts.models import DiagnosisReport
    from tests.support.kernel_runtime import spec

    kernel, root = make_kernel(tmp_path)
    kernel.operators["optimize"] = spec("SlotMutator", tmp_path / "ops.log")
    runtime = OrchestrationRuntime(kernel)
    runtime.start("attempt-0")
    inputs = [
        dict(
            attempt="attempt-0",
            parent=root.snapshot_id,
            ctx=OperatorContext(call_id="attempt-0", config={"slot": slot}),
            history=(),
            diagnosis=DiagnosisReport(root.snapshot_id, "Improve"),
        )
        for slot in range(3)
    ]
    keys = [f"attempt-0:proposal-{slot}" for slot in range(3)]
    results = runtime.map(runtime.operators.optimize, inputs=inputs, keys=keys)
    assert [r.failed for r in results] == [False, True, False]
    for slot in (0, 2):
        candidate = kernel.snapshots.load(results[slot].value["snapshot_id"])
        assert candidate.files["main.py"].content == b"pass\n" + f"# proposal {slot}\n".encode()
    workspaces = [kernel.journal.get(f"{key}:start:0")["workspace"]["path"] for key in keys]
    assert len(set(workspaces)) == 3
    assert (tmp_path / "ops.log").read_text().splitlines() == ["optimize"] * 3
    from corsi.kernel.state.candidates import CandidateTree

    node = CandidateTree(kernel.archive).query()[1]
    assert node["call_schema_version"] == 1
    assert [c["step_id"] for c in node["calls"]] == keys
    assert [c["status"] for c in node["calls"]] == ["completed", "failed", "completed"]
    assert [c["snapshot_id"] for c in node["calls"] if "snapshot_id" in c] == [
        results[0].value["snapshot_id"],
        results[2].value["snapshot_id"],
    ]


def test_repeated_rollout_calls_have_independent_evaluation_identity(tmp_path):
    from corsi.contracts.models import TrainTask

    kernel, root = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    runtime.start("attempt-0")
    item = dict(
        attempt="attempt-0",
        parent=root.snapshot_id,
        ctx=OperatorContext(call_id="attempt-0"),
        cached=(),
        tasks=(TrainTask("train", "Observe"),),
    )
    keys = ["attempt-0:observation-a", "attempt-0:observation-b"]
    results = runtime.map(runtime.operators.rollout, inputs=[item, item], keys=keys)
    assert all(not result.failed and result.value["complete"] for result in results)
    recorded = kernel.archive.query(kind="evaluation_recorded")
    assert {row["event"]["evaluation_id"] for row in recorded} == {key + ":train" for key in keys}
    before = (tmp_path / "eval.log").read_bytes()
    runtime.map(runtime.operators.rollout, inputs=[item, item], keys=keys)
    assert (tmp_path / "eval.log").read_bytes() == before
