# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Deterministic three-item training split for managed epoch tests."""

from tests.support.recipe_components import Benchmark


class EpochBenchmark(Benchmark):
    @classmethod
    def prepare(cls, config, context):
        result = super().prepare(config, context)
        original = next(task for task in result["tasks"] if task["split"] == "train")
        result["tasks"] = [t for t in result["tasks"] if t["split"] != "train"] + [
            dict(original, task_id=f"train-{i}", content_id=f"train-content-{i}") for i in range(3)
        ]
        return result
