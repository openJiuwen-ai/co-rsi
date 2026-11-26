# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Offline model and benchmark used only by S_08 real-process acceptance."""

import json
import os
from pathlib import Path
from types import SimpleNamespace

from corsi.contracts.models import FileState, ScopeSpec
from corsi.kernel.runtime import Kernel
from corsi.substrate.evaluation.evaluator import AdapterError, Recovery, Task
from corsi.substrate.metering.llm_meter import UsageMeter, UsageRecorder
from corsi.substrate.storage.archive import Archive
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot


class Usage:
    def model_dump(self, **kwargs):
        return dict(input_tokens=20, output_tokens=10)


class OfflineModel:
    metering = "external"

    def __init__(self, log, response, failures=0):
        self.log, self.response, self.failures = Path(log), response, failures

    async def invoke(self, *, messages):
        with self.log.open("a") as stream:
            stream.write(json.dumps(messages) + "\n")
        if len(self.log.read_text().splitlines()) <= self.failures:
            failure = AdapterError("temporary model outage", retryable=True)
            failure.usage_metadata, failure.response_model = Usage(), "offline"
            raise failure
        return SimpleNamespace(
            content=self.response, usage_metadata=Usage(), response_model="offline"
        )


class Target:
    execution_timeout = 5

    def __init__(self, directory, fail_all=False):
        self.directory, self.fail_all = directory, fail_all

    def execute(self, snapshot_id, task, *, timeout):
        if self.fail_all or task.task_id.endswith("bad"):
            raise AdapterError("offline facility unavailable", retryable=False)
        store = SnapshotStore(Path(self.directory), FileRules(lambda _: True, "all"))
        snapshot = store.load(snapshot_id)
        namespace = {}
        exec(compile(snapshot.files["main.py"].content, "main.py", "exec"), namespace)
        return dict(output=namespace["solve"](), status="completed", elapsed=0.01)


class Benchmark:
    grading_timeout = 5
    grader_id, runtime_id = "offline-grader-v1", "offline-runtime-v1"
    metrics = {
        "score": dict(
            unit="fraction", direction="maximize", aggregation="mean", zero_is_failure=True
        )
    }
    failure_scores = None

    def grade(self, task, output, *, timeout):
        return {"score": int(output["output"] == 2)}

    def aggregate(self, scores):
        return {"score": sum(s["score"] for s in scores) / len(scores)}


def spec(module, name, **config):
    return dict(module=module, name=name, config=config, retry_safe=True)


def make_kernel(
    directory,
    *,
    crash=None,
    response=None,
    fail_all=False,
    token_limit=None,
    max_attempts=1,
    model_failures=0,
):
    directory = Path(directory)
    store = SnapshotStore(directory, FileRules(lambda _: True, "all"))
    root = store.save(
        build_snapshot(
            {
                "main.py": FileState(b"def solve():\n    return 1\n", True),
                "reference.txt": FileState(b"Read-only reference"),
                "secret.txt": FileState(b"not visible"),
            }
        )
    )
    archive = Archive(directory / "run", "run", snapshots={"run": store})
    classes = {
        "select": ("greedy_best", "GreedyBest"),
        "rollout": ("full_or_random_sampler", "FullOrRandomSampler"),
        "diagnose": ("raw_passthrough", "RawPassthrough"),
        "optimize": ("direct_llm_patch", "DirectLLMPatch"),
        "filter": ("syntax_check", "SyntaxCheck"),
        "gate": ("simple_hillclimb_gate", "SimpleHillclimbGate"),
    }
    operators = {
        stage: spec(f"library.operators.{stage}.{module}", cls)
        for stage, (module, cls) in classes.items()
    }
    operators["optimize"]["config"] = dict(
        objective="Return the required result while preserving behavior"
    )
    if response is None:
        response = json.dumps(
            {
                "operations": [
                    {
                        "op": "replace",
                        "path": "main.py",
                        "old_text": "return 1",
                        "new_text": "return 2",
                    }
                ]
            }
        )
    model = dict(
        client=spec(
            "tests.support.operator_pipeline",
            "OfflineModel",
            log=str(directory / "model.jsonl"),
            response=response,
            failures=model_failures,
        ),
        provider="offline",
        model_name="offline",
    )

    def checkpoint(point):
        if point == crash:
            os._exit(79)

    kernel = Kernel(
        archive,
        store,
        operators,
        spec(
            "tests.support.operator_pipeline", "Target", directory=str(directory), fail_all=fail_all
        ),
        spec("tests.support.operator_pipeline", "Benchmark"),
        tuple(
            Task(f"{split}-{kind}", "v1", split, {})
            for split in ("train", "val", "test")
            for kind in ("good", "bad")
        ),
        scope=ScopeSpec(("main.py", "new.py"), ("reference.txt",)),
        implementation_id="offline-v1",
        primary_metric="score",
        run_seed=42,
        model=model,
        meter=UsageMeter("run", UsageRecorder(archive), token_limit=token_limit),
        evaluation_options=dict(recovery=Recovery(0)),
        max_attempts=max_attempts,
        checkpoint=checkpoint,
    )
    return kernel, root


if __name__ == "__main__":
    import sys

    kernel, root = make_kernel(sys.argv[1], **json.loads(sys.argv[2]))
    print(json.dumps(kernel.run(root)))
