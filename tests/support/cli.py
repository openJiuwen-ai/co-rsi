# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Evaluation components for CLI usage and failure-report acceptance."""

from corsi.substrate.evaluation.evaluator import AdapterError
from tests.support.recipe_components import Benchmark, Target


class MeteredTarget(Target):
    metering = "external"

    def execute(self, snapshot_id, task, *, timeout):
        result = super().execute(snapshot_id, task, timeout=timeout)
        result["token_usage"] = dict(
            provider="test", model="offline", usage=dict(input_tokens=4, output_tokens=2)
        )
        return result


class FailingBenchmark(Benchmark):
    def grade(self, task, output, *, timeout):
        raise AdapterError("Invalid candidate output", retryable=False)
