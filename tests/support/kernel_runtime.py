# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Importable operators for real subprocess lifecycle acceptance."""

import os
import subprocess
import sys
import time
from pathlib import Path

from corsi.contracts.models import (
    Decision,
    DiagnosisReport,
    FileState,
    RolloutPlan,
    ScopeSpec,
    Selection,
    Stage,
)
from corsi.kernel.execution.supervisor import RecoverableExecutionError
from corsi.kernel.runtime import Kernel
from corsi.substrate.evaluation.evaluator import Task
from corsi.substrate.storage.archive import Archive
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot


class Operators:
    def __init__(self, log, mode="normal"):
        self.log, self.mode = Path(log), mode

    def record(self, stage):
        with self.log.open("a") as stream:
            stream.write(stage + "\n")
        if self.mode == "retry" and stage == "diagnose":
            raise RecoverableExecutionError("temporary failure")

    def select(self, versions, history, ctx):
        self.record("select")
        return Selection(versions[-1].snapshot_id)

    def plan_rollout(self, parent, tasks, cached, ctx):
        self.record("rollout")
        if self.mode == "reuse" and cached:
            return RolloutPlan(cached[0].task_ids, cached[0].result_id)
        return RolloutPlan(tuple(t.task_id for t in tasks))

    def diagnose(self, parent, rollout, ctx):
        self.record("diagnose")
        return DiagnosisReport(parent.snapshot_id, "Improve source")

    def optimize(self, candidate, diagnosis, ctx):
        self.record("optimize")
        if self.mode == "no_change":
            return
        if self.mode == "scope":
            candidate.write_bytes("hidden.txt", b"violation")
            return
        if self.mode == "interrupt_optimize" and self.log.read_text().count("optimize") == 1:
            candidate.write_bytes("main.py", b"partial")
            Path(str(self.log) + ".ready").touch()
            time.sleep(60)
        assert candidate.read_bytes("main.py") != b"partial"
        candidate.write_bytes("main.py", candidate.read_bytes("main.py") + b"# improved\n")

    def check(self, parent, candidate, diff, rollout, ctx):
        self.record("filter")
        return Decision(self.mode not in ("reject", "reuse"), "checked")

    def decide(self, candidate, parent, ctx):
        self.record("gate")
        for report in (candidate, parent):
            assert "items" in report
            assert all(
                set(item) == {"task_id", "repetition", "status", "scores"}
                for item in report["items"]
            )
            assert "artifacts" not in report and "output" not in report
        return Decision(True, "accepted")

    def background(self, *, delay=60):
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        self.log.write_text(f"{os.getpid()} {child.pid}")
        time.sleep(delay)
        return "done"


class Target:
    metering = "external"
    execution_timeout = 5

    def __init__(self, log):
        self.log = Path(log)

    def execute(self, snapshot_id, task, *, timeout):
        with self.log.open("a") as stream:
            stream.write(f"execute:{task.task_id}\n")
        return dict(
            output=task.public_input,
            elapsed=0.01,
            status="completed",
            token_usage=dict(
                usage={"input_tokens": 3, "output_tokens": 2}, provider="test", model="test"
            ),
        )


class Benchmark:
    grading_timeout = 5
    grader_id = "grader-v1"
    runtime_id = "runtime-v1"
    metrics = {
        "score": {
            "unit": "fraction",
            "direction": "maximize",
            "aggregation": "mean",
            "zero_is_failure": True,
        }
    }
    failure_scores = None

    def __init__(self, log):
        self.log = Path(log)

    def grade(self, task, output, *, timeout):
        with self.log.open("a") as stream:
            stream.write(f"grade:{task.task_id}\n")
        return {"score": 1}

    def aggregate(self, scores):
        return {"score": sum(s["score"] for s in scores) / len(scores)}


def spec(name, log, **config):
    return dict(
        module="tests.support.kernel_runtime",
        name=name,
        config=dict(log=str(log), **config),
        retry_safe=True,
    )


def make_kernel(
    directory, *, crash=None, mode="normal", eval_crash=None, token_limit=None, **options
):
    directory = Path(directory)
    store = SnapshotStore(directory, FileRules(lambda _: True, "all"))
    root = store.save(build_snapshot({"main.py": FileState(b"pass\n")}))
    archive = Archive(directory / "run", "run", snapshots={"run": store})

    write = archive.write_json_artifact

    def save(path, fact):
        result = write(path, fact)
        if eval_crash is not None and fact.get("kind") == eval_crash:
            os._exit(78)
        return result

    archive.write_json_artifact = save

    def checkpoint(point):
        if point == crash:
            os._exit(77)

    from corsi.substrate.metering.llm_meter import UsageMeter, UsageRecorder

    meter = (
        None
        if token_limit is None
        else UsageMeter("run", UsageRecorder(archive), token_limit=token_limit)
    )
    kernel = Kernel(
        archive,
        store,
        {stage.value: spec("Operators", directory / "ops.log", mode=mode) for stage in Stage},
        spec("Target", directory / "eval.log"),
        spec("Benchmark", directory / "eval.log"),
        tuple(Task(s, s, s, {"input": s}) for s in ("train", "val", "test")),
        meter=meter,
        scope=ScopeSpec(("main.py",)),
        implementation_id="test-v1",
        checkpoint=checkpoint,
        **options,
    )
    return kernel, root


if __name__ == "__main__":
    import json

    kernel, root = make_kernel(sys.argv[1], **json.loads(sys.argv[2]))
    print(json.dumps(kernel.run(root)))


class MultiAngleDiagnoser(Operators):
    def diagnose(self, parent, rollout, ctx):
        from corsi.contracts.models import DiagnosticFinding

        self.record("diagnose")
        findings = tuple(
            DiagnosticFinding(
                f"Observation {angle}", f"Hypothesis {angle}", ("train",), ("main.py",), (), ""
            )
            for angle in range(3)
        )
        return DiagnosisReport(parent.snapshot_id, "Three angles", findings)


class SlotMutator(Operators):
    def optimize(self, candidate, diagnosis, ctx):
        self.record("optimize")
        if ctx.config["slot"] == 1:
            raise ValueError("Second proposal failed")
        candidate.write_bytes(
            "main.py",
            candidate.read_bytes("main.py") + f"# proposal {ctx.config['slot']}\n".encode(),
        )
