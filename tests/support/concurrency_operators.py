# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Barrier-controlled operators for real scheduling acceptance."""

import time
from pathlib import Path

from corsi.contracts.models import Selection


class BarrierSelect:
    def select(self, versions, history, ctx):
        directory = Path(ctx.config["directory"])
        slot = ctx.config["slot"]
        (directory / f"started-{slot}").touch()
        if slot == 0:
            until = time.monotonic() + 5
            while not (directory / "started-1").exists():
                if time.monotonic() > until:
                    raise TimeoutError("Second call did not start concurrently")
                time.sleep(0.01)
            time.sleep(0.15)
        return Selection(versions[0].snapshot_id)


class ProbeFilter:
    def check(self, parent, candidate, diff, rollout, ctx):
        from corsi.contracts.models import Decision

        report = ctx.probe.run(candidate.snapshot_id, ("train",))
        return Decision(report["complete"], "Nested probe completed")


class CrashSelect:
    def select(self, versions, history, ctx):
        directory = Path(ctx.config["directory"])
        slot = ctx.config["slot"]
        marker = directory / f"executed-{slot}"
        previous = marker.exists()
        marker.touch()
        if slot == 1:
            time.sleep(0.5)
        if slot == 2 and not previous:
            time.sleep(60)
        return Selection(versions[0].snapshot_id)


def crash_driver(directory):
    import os

    from corsi.contracts.models import OperatorContext, VersionSummary
    from corsi.contracts.validation import validate_selection
    from corsi.orchestration.runtime import BoundOperator, OrchestrationRuntime
    from tests.support.kernel_runtime import make_kernel

    directory = Path(directory)
    kernel, root = make_kernel(
        directory, concurrency=dict(max_operator_calls=3, max_active_workers=3)
    )
    kernel.operators["select"] = dict(
        module="tests.support.concurrency_operators", name="CrashSelect", retry_safe=True
    )
    runtime = OrchestrationRuntime(kernel)
    inputs = []
    for slot in range(3):
        attempt = f"attempt-{slot}"
        runtime.start(attempt)
        inputs.append(
            dict(
                attempt=attempt,
                versions=(VersionSummary(root.snapshot_id),),
                ctx=OperatorContext(
                    call_id=attempt, config=dict(directory=str(directory), slot=slot)
                ),
            )
        )

    def checkpoint(label):
        if (
            label == "select:result"
            and kernel.journal.get("call:select-0:terminal") is not None
            and kernel.journal.get("select-1:execution:0") is not None
        ):
            os._exit(79)

    kernel.checkpoint = checkpoint
    operator = BoundOperator(
        "select",
        lambda i: (i["attempt"], [i["versions"], (), i["ctx"]], None),
        lambda v, i: validate_selection(v, i["versions"]),
    )
    runtime.map(
        operator, inputs=inputs, keys=[f"select-{i}" for i in range(3)], batch_key="crash-round"
    )


def rollout_kernel(directory, crash=False):
    from corsi.kernel.execution.supervisor import encode
    from corsi.substrate.evaluation.evaluator import Task
    from tests.support.kernel_runtime import make_kernel

    kernel, root = make_kernel(
        directory,
        eval_crash="item" if crash else None,
        concurrency=dict(max_operator_calls=2, max_active_workers=2),
    )
    kernel.tasks = tuple(Task(s, s, "train", {"input": s}) for s in ("train", "train-2"))
    kernel.config["tasks"] = encode(kernel.tasks)
    return kernel, root


def rollout_driver(directory):
    from corsi.contracts.models import OperatorContext, TrainTask
    from corsi.orchestration.runtime import OrchestrationRuntime

    kernel, root = rollout_kernel(directory, crash=True)
    runtime = OrchestrationRuntime(kernel)
    runtime.start("attempt-0")
    runtime.call(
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


class EventWorker:
    def work(self, directory, mode):
        import os

        from corsi.substrate.telemetry.runtime_logging import emit

        directory = Path(directory)
        emit("worker_ready", message="visible before result")
        if mode == "no_result":
            os._exit(31)
        if mode == "failed":
            raise RuntimeError("Expected worker failure")
        until = time.monotonic() + 10
        while not (directory / "release").exists():
            if time.monotonic() > until:
                raise TimeoutError("Parent did not observe Worker event")
            time.sleep(0.01)
        return "done"


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 2 and sys.argv[2] == "rollout":
        rollout_driver(sys.argv[1])
    else:
        crash_driver(sys.argv[1])
