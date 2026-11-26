# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json
from pathlib import Path

from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from tests.support.ace_search import Benchmark as Benchmark
from tests.support.recipe_components import Target as BaseTarget


class Target(BaseTarget):
    def execute(self, snapshot_id, task, *, timeout):
        directory = Path(self.runtime["directory"])
        text = (
            SnapshotStore(directory, FileRules(lambda _: True, "test"))
            .load(snapshot_id)
            .files["solver.py"]
            .content.decode()
        )
        assert task.split == "train", "AHE must never score Gate or Test"
        score = int(
            ("return 1" not in text) if task.task_id == "train-0" else "return 3" not in text
        )
        with (directory / "target-calls.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(
                json.dumps(dict(snapshot=snapshot_id, split=task.split, score=score)) + "\n"
            )
        return dict(status="completed", output=score, elapsed=0.01)


class MinimizeBenchmark(Benchmark):
    failure_scores = {"score": 2}
    metrics = {
        "score": dict(Benchmark.metrics["score"], direction="minimize", zero_is_failure=False)
    }

    @classmethod
    def prepare(cls, config, context):
        result = super().prepare(config, context)
        result["conditions"]["failure_scores"] = cls.failure_scores
        return result
