# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Importable components for Recipe behavior and real-process recovery tests."""

import json
import time
from pathlib import Path
from types import SimpleNamespace

from corsi.substrate.configuration import fields
from corsi.substrate.evaluation.evaluator import AdapterError


class Target:
    execution_timeout = 5
    retry_safe = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    @classmethod
    def from_runtime(cls, config, runtime):
        assert "private_artifacts" not in runtime
        assert "grading" not in runtime["conditions"]
        instance = cls()
        instance.runtime = runtime
        return instance

    def execute(self, snapshot_id, task, *, timeout):
        return dict(status="completed", output=1, elapsed=0.01)


class Benchmark:
    grading_timeout = 5
    retry_safe = True
    grader_id, runtime_id = "recipe-test-grader", "recipe-test-runtime"
    metrics = {
        "score": dict(unit="count", direction="maximize", aggregation="mean", zero_is_failure=True)
    }
    failure_scores = None

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        result = fields(config, dict(log=None, failures=0, invalid=False, delay=0))
        if result["log"] is not None:
            result["log"] = str((base_dir / result["log"]).resolve())
        return result

    @classmethod
    def prepare(cls, config, context):
        count = 0
        if config["log"]:
            path = Path(config["log"])
            with path.open("a") as stream:
                stream.write(context.execution_id + "\n")
            count = len(path.read_text().splitlines())
        if config["delay"] and count == 1:
            time.sleep(config["delay"])
        if count <= config["failures"]:
            raise AdapterError("temporary preparation failure", retryable=True)
        public = context.write_json("public/input.json", {"value": 1})
        private = context.write_json("private/answer.json", {"answer": 1})
        return dict(
            schema_version=1,
            tasks=[
                dict(
                    task_id=split,
                    content_id="content-" + split,
                    split=split,
                    public_input={"data": private if config["invalid"] else public},
                )
                for split in ("train", "val", "test")
            ],
            public_artifacts=[public],
            private_artifacts=[private],
            conditions=dict(
                grader_id=cls.grader_id,
                runtime_id=cls.runtime_id,
                metrics=cls.metrics,
                failure_scores=None,
                execution={},
                grading={"answer": private},
            ),
        )

    @classmethod
    def from_runtime(cls, config, runtime):
        assert runtime["private_artifacts"]
        return cls()

    def grade(self, task, output, *, timeout):
        return {"score": output["output"]}

    def aggregate(self, scores):
        return {"score": sum(item["score"] for item in scores) / len(scores)}


class Usage:
    def model_dump(self, **kwargs):
        return dict(input_tokens=20, output_tokens=10)


class OfflineModel:
    metering = "external"

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        result = fields(config, {"log": "model.jsonl"})
        result["log"] = str((base_dir / result["log"]).resolve())
        return result

    def __init__(self, log):
        self.log = Path(log)

    async def invoke(self, *, messages):
        with self.log.open("a") as stream:
            stream.write(json.dumps(messages) + "\n")
        response = {
            "operations": [
                {
                    "op": "replace",
                    "path": "solver.py",
                    "old_text": "return 1",
                    "new_text": "return 1  # optimized",
                }
            ]
        }
        return SimpleNamespace(
            content=json.dumps(response), usage_metadata=Usage(), response_model="offline"
        )


class SlowTarget(Target):
    @classmethod
    def normalize_config(cls, config, *, base_dir):
        time.sleep(60)
        return {}


class UnsupportedDiagnose:
    required_capabilities = ("ask",)

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    def diagnose(self, parent, rollout, ctx):
        raise AssertionError("Unsupported capabilities must be rejected during loading")


class WorkspaceEdit:
    def __init__(self, fail_after_first=False):
        self.fail_after_first = fail_after_first

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {"fail_after_first": False})

    def optimize(self, candidate, diagnosis, ctx):
        candidate.write_bytes("solver.py", b"def solve():\n    return 2\n")
        ctx.record("first-write", dict(path="solver.py"))
        if self.fail_after_first:
            raise ValueError("failure after first write")
        candidate.write_bytes("solver.py", b"def solve():\n    return 3\n")


class AlternateBenchmark(Benchmark):
    grader_id = "recipe-test-alternate-grader"


class VersionedBenchmark(Benchmark):
    def __init__(self):
        import os

        self.revision = os.environ.get("CORSI_TEST_GRADER_REVISION")
        if self.revision == "changed-conditions":
            self.grader_id += "-new-protocol"

    def grade(self, task, output, *, timeout):
        if self.revision == "compatible-upgrade":
            return {"score": float(output["output"])}
        return super().grade(task, output, timeout=timeout)

    @classmethod
    def prepare(cls, config, context):
        prepared = super().prepare(config, context)
        prepared["conditions"]["grader_id"] = cls().grader_id
        return prepared

    @classmethod
    def from_runtime(cls, config, runtime):
        instance = super().from_runtime(config, runtime)
        if instance.grader_id != runtime["conditions"]["grader_id"]:
            raise ValueError("Grader no longer consumes these prepared resources")
        return instance


class VersionedTarget(Target):
    @property
    def allow_failure_scores(self):
        import os

        return os.environ.get("CORSI_TEST_GRADER_REVISION") == "changed-target"


class TreeScoreTarget(Target):
    def execute(self, snapshot_id, task, *, timeout):
        import re

        from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore

        snapshots = SnapshotStore(self.runtime["directory"], FileRules(lambda _: True, "tree-test"))
        solver = snapshots.load(snapshot_id).files["solver.py"]
        score = int(re.search(rb"return (\d+)", solver).group(1))
        return dict(status="completed", output=score, elapsed=0.01)


class TreeJointDiagnosis:
    joint_parents = True
    provided_plan_formats = ("joint-diagnosis-v1",)

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    def diagnose(self, parent, rollout, ctx):
        from corsi.contracts.models import DiagnosisReport

        comparison = "Compare each parent's public Train report"
        directions = [
            dict(
                branch_slot=row["branch_slot"], parent_snapshot_id=row["parent"],
                direction=f"Explore slot {row['branch_slot']}",
                rationale="Different solver alternatives", verification_plan="Score solver",
            )
            for row in ctx.inputs["joint_branches"]
        ]
        return DiagnosisReport(parent.snapshot_id, comparison, plan=json.dumps(
            dict(format="joint-diagnosis-v1", comparison=comparison, directions=directions),
        ))


class TreeSlotEdit:
    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    def optimize(self, candidate, diagnosis, ctx):
        if ctx.call_id == "attempt-0-branch-0":
            candidate.write_bytes("solver.py", b"def solve():\n    return 2\n")


class SlowGrader(Benchmark):
    @classmethod
    def prepare(cls, config, context):
        result = super().prepare(config, context)
        template = next(task for task in result["tasks"] if task["split"] == "val")
        result["tasks"] = [task for task in result["tasks"] if task["split"] != "val"]
        result["tasks"].extend(
            dict(template, task_id=f"val-{index}", content_id=f"content-val-{index}")
            for index in range(8)
        )
        return result

    def grade(self, task, output, *, timeout):
        time.sleep(0.5)
        return super().grade(task, output, timeout=timeout)


class MixedSlowGrader(SlowGrader):
    def grade(self, task, output, *, timeout):
        time.sleep(0.25)
        if task.task_id == "val-2" and task.repetition == 2:
            raise AdapterError("fixture grading failure")
        return {"score": 0 if task.task_id == "val-0" else output["output"]}
