# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Frozen plans, full call terminals and real bounded executions."""

import pytest

from corsi.contracts.models import OperatorContext
from corsi.orchestration.runtime import OrchestrationRuntime
from tests.support.durable_concurrency import items, select_operator
from tests.support.kernel_runtime import make_kernel


def test_reverse_completion_is_bounded_and_returns_plan_order(tmp_path):
    kernel, root = make_kernel(
        tmp_path, concurrency=dict(max_operator_calls=3, max_active_workers=2)
    )
    kernel.operators["select"] = dict(
        module="tests.support.concurrency_operators", name="BarrierSelect"
    )
    runtime = OrchestrationRuntime(kernel)
    inputs = items(runtime, root, tmp_path)
    keys = [f"select-{i}" for i in range(3)]
    result = runtime.map(
        select_operator(), inputs=inputs, keys=keys, batch_key="round", max_concurrency=3
    )
    assert [r.key for r in result] == keys
    assert all(not r.failed and r.value.parent_id == root.snapshot_id for r in result)
    executions = [kernel.journal.get(f"{key}:execution:0")["execution"] for key in keys]
    assert executions[1]["ended_at"] < executions[0]["ended_at"]
    boundaries = sorted(
        [(e["started_at"], 1) for e in executions] + [(e["ended_at"], -1) for e in executions]
    )
    active = peak = 0
    for _, change in boundaries:
        active += change
        peak = max(peak, active)
    assert peak == 2
    assert runtime.map(select_operator(), inputs=inputs, keys=keys, batch_key="round") == result
    assert len(kernel.archive.query(kind="stage_result")) == 3
    with pytest.raises(ValueError, match="identity conflict"):
        runtime.map(select_operator(), inputs=inputs[::-1], keys=keys[::-1], batch_key="round")


def test_waiting_filter_lends_one_execution_slot_to_probe(tmp_path):
    import json

    from corsi.contracts.models import DiagnosisReport
    from corsi.substrate.telemetry.runtime_logging import run_log_scope

    kernel, root = make_kernel(
        tmp_path, concurrency=dict(max_operator_calls=2, max_active_workers=1)
    )
    kernel.operators["filter"] = dict(
        module="tests.support.concurrency_operators", name="ProbeFilter"
    )
    runtime = OrchestrationRuntime(kernel)
    runtime.start("attempt-0")
    ctx = OperatorContext(call_id="attempt-0")
    with run_log_scope(kernel.archive.directory, "run"):
        report = runtime.evaluate("baseline", root.snapshot_id, "train", "attempt-0")
        mutation = runtime.call(
            runtime.operators.optimize,
            input=dict(
                attempt="attempt-0",
                parent=root.snapshot_id,
                ctx=ctx,
                history=(),
                diagnosis=DiagnosisReport(root.snapshot_id, "Improve"),
            ),
            key="mutation",
        )
        result = runtime.call(
            runtime.operators.filter,
            input=dict(
                attempt="attempt-0",
                parent=root.snapshot_id,
                mutation=mutation,
                report=report,
                ctx=ctx,
                history=(),
            ),
            key="filter",
        )
    assert result.accepted
    observations = [
        json.loads(line)
        for p in (kernel.archive.directory / "observability").glob("events-*.jsonl")
        for line in p.read_text().splitlines()
    ]
    assert any(e["kind"] == "execution_waiting_child" for e in observations)
    assert all(e["active"] <= 1 for e in observations if "active" in e)
    assert kernel.journal.get("call:filter:terminal")["status"] == "completed"


def test_inflight_usage_start_is_not_settled_as_unknown(tmp_path):
    import hashlib
    from types import SimpleNamespace

    from corsi.kernel.execution.supervisor import publish
    from corsi.kernel.execution.worker_model import collect_usage

    kernel, _ = make_kernel(tmp_path, token_limit=100)
    execution_id = "run:still-running:0"
    directory = kernel.executor.directory / hashlib.sha256(execution_id.encode()).hexdigest()
    (directory / "usage-starts").mkdir(parents=True)
    publish(
        directory / "usage-starts/call.json",
        dict(call_id="model-call", context=dict(run_id="run"), provider="test", model="test"),
    )
    kernel.coordinator.executions.append(
        SimpleNamespace(request=SimpleNamespace(args=(execution_id,)), done=False)
    )
    collect_usage(kernel.executor, kernel.archive, kernel.meter)
    assert not kernel.archive.query(kind="usage_recorded")
    assert kernel.meter.summary()["known_calls"] == 0


def test_settled_budget_stops_next_dispatch_and_drains_admitted_calls(tmp_path):
    from corsi.substrate.metering.llm_meter import BudgetExhausted, CallContext

    kernel, root = make_kernel(
        tmp_path, concurrency=dict(max_operator_calls=3, max_active_workers=2), token_limit=1
    )
    runtime = OrchestrationRuntime(kernel)
    inputs = items(runtime, root, tmp_path)

    def settle(value, item, key):
        kernel.meter.record(
            key,
            CallContext(run_id="run", purpose="worker_usage", stage="select"),
            dict(input_tokens=3, output_tokens=2),
            provider="test",
            model="test",
        )
        return value

    with pytest.raises(BudgetExhausted):
        runtime.map(
            select_operator(settle),
            inputs=inputs,
            keys=[f"budget-{i}" for i in range(3)],
            batch_key="budget",
        )
    assert kernel.journal.get("budget-2:execution:0") is None
    assert kernel.journal.get("call:budget-0:terminal")["status"] == "completed"
    assert kernel.journal.get("call:budget-1:terminal")["status"] == "completed"
    assert kernel.meter.summary()["known_tokens"] == 10
    assert len(kernel.archive.query(kind="usage_recorded")) == 2
    assert not kernel.coordinator.executions


def test_cancel_stops_queued_work_and_confirms_inflight_cleanup(tmp_path):
    from corsi.substrate.metering.llm_meter import BudgetExhausted

    kernel, root = make_kernel(
        tmp_path,
        concurrency=dict(max_operator_calls=3, max_active_workers=2),
        cancelled=lambda: (tmp_path / "started-0").exists(),
    )
    kernel.operators["select"] = dict(
        module="tests.support.concurrency_operators", name="BarrierSelect"
    )
    runtime = OrchestrationRuntime(kernel)
    with pytest.raises(BudgetExhausted):
        runtime.map(
            select_operator(),
            inputs=items(runtime, root, tmp_path),
            keys=[f"cancel-{i}" for i in range(3)],
            batch_key="cancel",
        )
    assert not (tmp_path / "started-2").exists()
    kernel.executor.reconcile()
    assert not kernel.coordinator.executions


def test_multiple_rollouts_share_the_same_execution_quota(tmp_path):
    import json

    from corsi.contracts.models import TrainTask
    from tests.support.concurrency_operators import rollout_kernel

    kernel, root = rollout_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    runtime.start("attempt-0")
    item = dict(
        attempt="attempt-0",
        parent=root.snapshot_id,
        ctx=OperatorContext(call_id="attempt-0"),
        cached=(),
        tasks=(TrainTask("train", "Observe"), TrainTask("train-2", "Observe")),
    )
    keys = ("rollout-0", "rollout-1")
    results = runtime.map(
        runtime.operators.rollout, inputs=(item, item), keys=keys, batch_key="rollouts"
    )
    assert all(not result.failed and result.value["complete"] for result in results)
    assert [r.value["evaluation_id"] for r in results] == [key + ":train" for key in keys]
    intervals = []
    for directory in kernel.executor.directory.iterdir():
        owner = json.loads((directory / "owner.json").read_bytes())
        end = json.loads((directory / "finished.json").read_bytes())
        intervals.extend(((owner["started_at"], 1), (end["ended_at"], -1)))
    active = peak = 0
    for _, change in sorted(intervals):
        active += change
        peak = max(peak, active)
    assert peak == 2
    assert len(kernel.archive.query(kind="call_result")) == 2


def test_batch_keeps_results_without_statistics_projection(tmp_path):
    kernel, root = make_kernel(
        tmp_path, concurrency=dict(max_operator_calls=3, max_active_workers=2)
    )
    kernel.operators["select"] = dict(
        module="tests.support.concurrency_operators", name="BarrierSelect"
    )
    runtime = OrchestrationRuntime(kernel)
    inputs = items(runtime, root, tmp_path)
    keys = [f"view-{i}" for i in range(3)]
    runtime.map(select_operator(), inputs=inputs, keys=keys, batch_key="view")
    batch = kernel.journal.get("batch:view:result")
    assert batch == dict(keys=keys, statuses=["completed"] * 3)
    before = kernel.archive.query(kind="call_result")
    runtime.map(select_operator(), inputs=inputs, keys=keys, batch_key="view")
    assert kernel.journal.get("batch:view:result") == batch
    assert kernel.archive.query(kind="call_result") == before
    assert len(kernel.archive.query(kind="recovery_recorded")) == 3
    assert not (kernel.archive.directory / "observability/consumers").exists()
