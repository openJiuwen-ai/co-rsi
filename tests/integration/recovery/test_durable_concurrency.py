# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Frozen plans, full call terminals and real bounded executions."""

import pytest

from corsi.contracts.models import OperatorContext
from corsi.contracts.validation import InvalidOperatorOutput
from corsi.orchestration.runtime import OrchestrationRuntime
from tests.support.durable_concurrency import items, select_operator
from tests.support.kernel_runtime import make_kernel


def test_complete_terminal_survives_reconstruction(tmp_path):
    kernel, root = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    item = items(runtime, root, tmp_path, 1)[0]
    seen = []

    def complete(value, item, key):
        seen.append(key)
        return dict(parent=value.parent_id, evaluated=True)

    first = runtime.call(select_operator(complete), input=item, key="call")
    rebuilt, _ = make_kernel(tmp_path)
    assert (
        OrchestrationRuntime(rebuilt).call(select_operator(complete), input=item, key="call")
        == first
    )
    assert seen == ["call"]
    assert rebuilt.journal.get("call:call:terminal")["status"] == "completed"


def test_business_failure_is_saved_and_restored_without_revalidation(tmp_path):
    kernel, root = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    item = items(runtime, root, tmp_path, 1)[0]

    def reject(value, item):
        raise InvalidOperatorOutput("Rejected evidence")

    with pytest.raises(InvalidOperatorOutput, match="Rejected evidence"):
        runtime.call(select_operator(validate=reject), input=item, key="call")
    rebuilt, _ = make_kernel(tmp_path)
    with pytest.raises(InvalidOperatorOutput, match="Rejected evidence"):
        OrchestrationRuntime(rebuilt).call(select_operator(), input=item, key="call")
    assert (tmp_path / "ops.log").read_text().splitlines() == ["select"]


def test_after_stage_before_complete_reuses_execution(tmp_path):
    kernel, root = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    item = items(runtime, root, tmp_path, 1)[0]

    def interrupt(value, item, key):
        raise KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        runtime.call(select_operator(interrupt), input=item, key="call")
    assert kernel.journal.get("call:call:terminal") is None
    rebuilt, _ = make_kernel(tmp_path)
    value = OrchestrationRuntime(rebuilt).call(
        select_operator(lambda v, i, k: dict(parent=v.parent_id)), input=item, key="call"
    )
    assert value == dict(parent=root.snapshot_id)
    assert (tmp_path / "ops.log").read_text().splitlines() == ["select"]


def test_batch_pairs_each_input_and_key_before_dispatch(tmp_path):
    kernel, root = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    inputs = items(runtime, root, tmp_path, 2)
    keys = ("select-first", "select-second")
    operator = select_operator(lambda value, item, key: (item["ctx"].config["slot"], key))

    with pytest.raises(ValueError, match="one nonempty key each"):
        runtime.map(operator, inputs=inputs, keys=keys[:1], batch_key="paired")
    assert kernel.journal.get("batch:paired:plan") is None
    assert not kernel.archive.query(kind="call_result")

    results = runtime.map(operator, inputs=inputs, keys=keys, batch_key="paired")
    assert [(result.key, tuple(result.value)) for result in results] == [
        ("select-first", (0, "select-first")),
        ("select-second", (1, "select-second")),
    ]


def test_process_crash_recovers_partial_batch_without_reexecuting_saved_calls(tmp_path):
    import os
    import subprocess
    import sys
    import time

    from corsi.kernel.execution.supervisor import ExecutionUncertain

    process = subprocess.run(
        [sys.executable, "-m", "tests.support.concurrency_operators", str(tmp_path)],
        env=dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path)),
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert process.returncode == 79, process.stderr
    kernel, root = make_kernel(
        tmp_path, concurrency=dict(max_operator_calls=3, max_active_workers=3)
    )
    kernel.operators["select"] = dict(
        module="tests.support.concurrency_operators", name="CrashSelect", retry_safe=True
    )
    until = time.monotonic() + 10
    while True:
        try:
            kernel.executor.reconcile()
            break
        except ExecutionUncertain:
            if time.monotonic() > until:
                raise
            time.sleep(0.05)
    runtime = OrchestrationRuntime(kernel)
    inputs = items(runtime, root, tmp_path)
    results = runtime.map(
        select_operator(),
        inputs=inputs,
        keys=[f"select-{i}" for i in range(3)],
        batch_key="crash-round",
    )
    assert all(not result.failed for result in results)
    assert kernel.journal.get("select-0:start:1") is None
    assert kernel.journal.get("select-1:start:1") is None
    assert kernel.journal.get("select-2:start:1") is not None
    assert len(kernel.archive.query(kind="call_result")) == 3


def test_rollout_process_exit_during_postprocessing_reuses_completed_sample(tmp_path):
    import os
    import subprocess
    import sys

    from corsi.contracts.models import TrainTask
    from tests.support.concurrency_operators import rollout_kernel

    process = subprocess.run(
        [sys.executable, "-m", "tests.support.concurrency_operators", str(tmp_path), "rollout"],
        env=dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path)),
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert process.returncode == 78, process.stderr
    kernel, root = rollout_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    assert kernel.journal.get("rollout") is not None
    assert kernel.journal.get("call:rollout:terminal") is None
    result = runtime.call(
        runtime.operators.rollout,
        key="rollout",
        input=dict(
            attempt="attempt-0",
            parent=root.snapshot_id,
            ctx=OperatorContext(call_id="attempt-0"),
            cached=(),
            tasks=(TrainTask("train", "Observe"), TrainTask("train-2", "Observe")),
        ),
    )
    assert result["complete"] and result["evaluation_id"] == "rollout:train"
    assert (tmp_path / "ops.log").read_text().splitlines() == ["rollout"]
    assert (tmp_path / "eval.log").read_text().splitlines() == [
        "execute:train",
        "grade:train",
        "execute:train-2",
        "grade:train-2",
    ]
    assert len(kernel.archive.query(kind="call_result")) == 1


def test_unknown_execution_termination_blocks_replacement(tmp_path):
    import hashlib

    from corsi.kernel.execution.supervisor import ExecutionUncertain, publish

    kernel, root = make_kernel(tmp_path)
    runtime = OrchestrationRuntime(kernel)
    item = items(runtime, root, tmp_path, 1)[0]
    execution_id = "run:unknown:0"
    directory = kernel.executor.directory / hashlib.sha256(execution_id.encode()).hexdigest()
    directory.mkdir()
    publish(directory / "request.json", dict(execution_id=execution_id))
    kernel.journal.put(
        "unknown:start:0",
        dict(execution_id=execution_id, ordinal=0, args=[], workspace=None, started_at=1),
    )
    with pytest.raises(ExecutionUncertain):
        runtime.call(select_operator(), input=item, key="unknown")
    assert kernel.journal.get("unknown:start:1") is None
    assert not (tmp_path / "ops.log").exists()


def test_restart_after_fixed_deadline_does_not_refresh_or_dispatch(tmp_path):
    import os
    import subprocess
    import sys
    import time

    from corsi.kernel.execution.supervisor import ExecutionFailed

    program = """
import os, sys
from pathlib import Path
from tests.support.kernel_runtime import make_kernel
from tests.support.durable_concurrency import items, select_operator
from corsi.orchestration.runtime import OrchestrationRuntime
kernel, root = make_kernel(Path(sys.argv[1]), stage_timeout=.15, crash="select:started")
runtime = OrchestrationRuntime(kernel)
item = items(runtime, root, Path(sys.argv[1]), 1)[0]
runtime.call(select_operator(), input=item, key="deadline")
"""
    result = subprocess.run(
        [sys.executable, "-c", program, str(tmp_path)],
        env=dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path)),
        timeout=10,
    )
    assert result.returncode == 77
    kernel, root = make_kernel(tmp_path, stage_timeout=0.15)
    original = kernel.journal.get("deadline:deadline")
    time.sleep(max(0, original["deadline"] - time.time()) + 0.02)
    runtime = OrchestrationRuntime(kernel)
    item = items(runtime, root, tmp_path, 1)[0]
    with pytest.raises(ExecutionFailed):
        runtime.call(select_operator(), input=item, key="deadline")
    assert kernel.journal.get("deadline:deadline") == original
    assert kernel.journal.get("deadline:start:1") is None
    assert not (tmp_path / "ops.log").exists()


def test_saved_historical_concurrency_identity_resumes_with_new_names(tmp_path):
    import copy

    old, root = make_kernel(
        tmp_path, max_attempts=0, concurrency=dict(max_operator_calls=2, max_active_workers=2)
    )
    old.config["concurrency"] = dict(calls=2, executions=2)
    old.run(root)
    before = copy.deepcopy(old.journal.get("run"))
    resumed, root = make_kernel(
        tmp_path, max_attempts=0, concurrency=dict(max_operator_calls=2, max_active_workers=2)
    )
    resumed.run(root)
    assert resumed.journal.get("run") == before
    changed, root = make_kernel(
        tmp_path, max_attempts=0, concurrency=dict(max_operator_calls=3, max_active_workers=2)
    )
    with pytest.raises(ValueError, match="identity changed"):
        changed.run(root)
