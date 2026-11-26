# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Managed call identity and batch results through real execution."""

import pytest

from corsi.contracts.models import OperatorContext, VersionSummary
from corsi.contracts.validation import InvalidOperatorOutput, validate_selection
from corsi.orchestration.runtime import BoundOperator, OrchestrationRuntime
from tests.support.kernel_runtime import make_kernel


def selection_operator():
    def prepare(item):
        attempt, versions = item
        return attempt, [versions, (), OperatorContext(call_id=attempt)], None

    return BoundOperator("select", prepare, lambda value, item: validate_selection(value, item[1]))


def test_call_identity_and_reuse(tmp_path):
    kernel, root = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    op = selection_operator()
    item = ("attempt-0", (VersionSummary(root.snapshot_id),))
    runtime.start("attempt-0")
    first = runtime.call(op, input=item, key="attempt-0:select")
    assert runtime.call(op, input=item, key="attempt-0:select") == first
    with pytest.raises(ValueError, match="identity conflict"):
        runtime.call(
            op, input=("attempt-0", (VersionSummary("different"),)), key="attempt-0:select"
        )
    assert (tmp_path / "ops.log").read_text().splitlines() == ["select"]


def test_map_checks_keys_before_execution(tmp_path):
    kernel, root = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    item = ("attempt-0", (VersionSummary(root.snapshot_id),))
    for keys in [("same", "same"), ("one",), ("valid", "runtime:reserved")]:
        with pytest.raises(ValueError):
            runtime.map(selection_operator(), inputs=[item, item], keys=keys)
    assert not (tmp_path / "ops.log").exists()


def test_map_preserves_partial_success(tmp_path):
    kernel, root = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    base = selection_operator()

    def validate(value, item):
        if item[0] == "attempt-1":
            raise InvalidOperatorOutput("Rejected test output")
        return base.validate(value, item)

    op = BoundOperator("select", base.prepare, validate)
    inputs = [(f"attempt-{i}", (VersionSummary(root.snapshot_id),)) for i in range(3)]
    keys = [f"attempt-{i}:select" for i in range(3)]
    for item in inputs:
        runtime.start(item[0])
    results = runtime.map(op, inputs=inputs, keys=keys)
    assert [r.key for r in results] == keys
    assert [r.failed for r in results] == [False, True, False]
    assert results[0].value.parent_id == results[2].value.parent_id == root.snapshot_id


def test_saved_state_is_immutable(tmp_path):
    kernel, _ = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    value = {"candidates": ["a"], "next": "gate"}
    assert runtime.load_state("round-0") is None
    runtime.save_state(key="round-0", value=value)
    value["candidates"].append("b")
    assert runtime.load_state("round-0")["candidates"] == ["a"]
    with pytest.raises(ValueError, match="identity conflict"):
        runtime.save_state(key="round-0", value=value)


def test_mapping_order_does_not_change_call_identity(tmp_path):
    kernel, root = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    base = selection_operator()
    op = BoundOperator(
        "select",
        lambda item: base.prepare(item["selection"]),
        lambda value, item: base.validate(value, item["selection"]),
    )
    item = ("attempt-0", (VersionSummary(root.snapshot_id),))
    runtime.start("attempt-0")
    first = runtime.call(op, input={"selection": item, "metadata": {"a": 1, "b": 2}}, key="select")
    restored = {"metadata": {"b": 2, "a": 1}, "selection": item}
    assert runtime.call(op, input=restored, key="select") == first
    assert (tmp_path / "ops.log").read_text().splitlines() == ["select"]


def test_guardrail_cannot_supply_formal_adoption_evidence(tmp_path):
    from corsi.contracts.models import Decision
    from corsi.kernel.execution.supervisor import encode

    kernel, _ = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    decision = Decision(True, "screening passed")
    kernel.journal.put("attempt-0:gate", dict(value=encode(decision)))
    kernel.journal.put("call:attempt-0:gate:identity", dict(role="guardrail"))
    with pytest.raises(ValueError, match="formal Gate"):
        runtime.conclude_gate("attempt-0", "parent", "candidate", decision, (), accept=True)
    assert kernel.archive.accepted_versions() == []


def test_unretained_candidate_cannot_be_activated_or_promoted(tmp_path):
    kernel, _ = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    for action in (runtime.activate, runtime.promote):
        with pytest.raises(ValueError, match="retention decision"):
            action("unretained", key="candidate:decision")
    assert kernel.archive.accepted_versions() == []


def test_generic_terminal_and_final_selection_cannot_bypass_retention(tmp_path):
    kernel, _ = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    for status in ("promoted", "admitted", "updated"):
        with pytest.raises(ValueError, match="evidence check"):
            runtime.finish_attempt("attempt-0", status, "unchecked", candidate="unretained")
    with pytest.raises(ValueError, match="retention decision"):
        runtime.finish_selected("done", ["unretained"], "unretained")
    with pytest.raises(ValueError, match="recorded mutation"):
        runtime.retain_update("attempt-0", "parent", "unretained", "unchecked")
    assert runtime.terminal("attempt-0") is None
    assert runtime.load_record("run:finished") is None


def test_changed_report_cannot_be_used_as_recorded_evidence(tmp_path):
    from copy import deepcopy

    from corsi.contracts.validation import InvalidEvaluationResult

    kernel, root = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    report = runtime.evaluate("evidence", root.snapshot_id, "val")
    runtime.require_recorded_report(report)
    changed = deepcopy(report)
    changed["metrics"]["score"] = 999
    with pytest.raises(InvalidEvaluationResult, match="recorded evaluation"):
        runtime.require_recorded_report(changed)


def test_manual_report_cannot_supply_evolution_decision_evidence(tmp_path):
    from corsi.contracts.validation import InvalidEvaluationResult

    kernel, root = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    report = runtime.evaluate("manual-evidence", root.snapshot_id, "val", invocation="manual")
    with pytest.raises(InvalidEvaluationResult, match="Manual evaluation"):
        runtime.require_recorded_report(report)
