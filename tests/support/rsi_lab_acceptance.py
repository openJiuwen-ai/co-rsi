# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Small deterministic components for real Lab/Docker acceptance.

The acceptance setup copies this module into an isolated library and registers
its orchestration entry there. Production registries are never modified.
"""

import asyncio
import json
import os
import signal
import time
from pathlib import Path
from types import SimpleNamespace

from corsi.contracts.models import DiagnosisReport, OperatorContext
from corsi.substrate.configuration import fields
from corsi.substrate.telemetry.runtime_logging import emit


def normalize_config(config):
    return fields(config, dict(directory="/work/controls", serial=False))


def prepare(config, **requirements):
    return normalize_config(config), {}, False


def interrupt_coordinator(signum, frame):
    # Let the real framework close parent-death pipes and collect termination
    # evidence. This is a test fault, not a synthetic finished.json.
    raise InterruptedError("Controlled Lab coordinator interruption")


class Orchestrator:
    def run(self, ctx):
        runtime = ctx.runtime
        runtime.evaluate("baseline", ctx.root, "val")
        runtime.start("attempt-0")
        report = runtime.evaluate("train-input", ctx.root, "train", "attempt-0")
        inputs = [
            dict(
                attempt="attempt-0",
                parent=ctx.root,
                report=report,
                ctx=OperatorContext(
                    call_id="attempt-0",
                    config=dict(marker=marker, directory=ctx.config["directory"]),
                ),
            )
            for marker in ("A", "B")
        ]
        directory = Path(ctx.config["directory"])
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "coordinator.pid").write_text(str(os.getpid()))
        previous = signal.signal(signal.SIGUSR1, interrupt_coordinator)
        try:
            result = runtime.map(
                ctx.operators.diagnose,
                inputs=inputs,
                keys=["A", "B"],
                batch_key="lab-concurrent",
                max_concurrency=1 if ctx.config["serial"] else 2,
            )
        finally:
            signal.signal(signal.SIGUSR1, previous)
        if any(item.failed for item in result):
            raise RuntimeError("Acceptance call failed")
        runtime.finish_attempt(
            "attempt-0", "no_change", "Acceptance only observes calls", parent=ctx.root
        )
        return runtime.finish_selected("attempt_limit", [ctx.root], ctx.root)


class Diagnose:
    retry_safe = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    def diagnose(self, parent, rollout, ctx):
        directory = Path(ctx.config["directory"])
        directory.mkdir(parents=True, exist_ok=True)
        marker = ctx.config["marker"]
        with (directory / "invocations.jsonl").open("a") as stream:
            stream.write(json.dumps(dict(marker=marker, at=time.time())) + "\n")
        emit("worker_ready", message=f"Acceptance {marker}")
        (directory / f"started-{marker}").touch()
        until = time.monotonic() + 180
        while marker == "B" and not (directory / "release-B").exists():
            if time.monotonic() > until:
                raise TimeoutError("Acceptance B was not released")
            time.sleep(0.05)
        reply = asyncio.run(
            ctx.model.invoke(messages=[dict(role="user", content=f"Reply OK {marker}")])
        )
        return DiagnosisReport(parent.snapshot_id, reply.content)


class Usage:
    def model_dump(self, **kwargs):
        return dict(input_tokens=20, output_tokens=10)


class OfflineModel:
    metering = "external"

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    async def invoke(self, *, messages):
        return SimpleNamespace(content="OK", usage_metadata=Usage(), response_model="offline-lab")


class Target:
    metering = "external"
    retry_safe = True
    execution_timeout = 5

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    @classmethod
    def from_runtime(cls, config, runtime):
        return cls()

    def execute(self, snapshot_id, task, *, timeout):
        return dict(
            status="completed",
            output=1,
            elapsed=0.01,
            token_usage=dict(
                usage=dict(input_tokens=3, output_tokens=2), provider="test", model="offline-lab"
            ),
        )


class Benchmark:
    grader_id, runtime_id = "lab-grader", "lab-runtime"
    metrics = dict(
        score=dict(unit="count", direction="maximize", aggregation="mean", zero_is_failure=True)
    )
    failure_scores = None
    grading_timeout = 5
    retry_safe = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    @classmethod
    def prepare(cls, config, context):
        return dict(
            schema_version=1,
            tasks=[
                dict(task_id=s, content_id=s, split=s, public_input=dict(input=s))
                for s in ("train", "val", "test")
            ],
            public_artifacts=[],
            private_artifacts=[],
            conditions=dict(
                grader_id="lab-grader",
                runtime_id="lab-runtime",
                metrics=dict(
                    score=dict(
                        unit="count", direction="maximize", aggregation="mean", zero_is_failure=True
                    )
                ),
                failure_scores=None,
                execution={},
                grading={},
            ),
        )

    @classmethod
    def from_runtime(cls, config, runtime):
        return cls()

    def grade(self, task, output, *, timeout):
        return dict(score=output["output"])

    def aggregate(self, scores):
        return dict(score=sum(item["score"] for item in scores) / len(scores))
