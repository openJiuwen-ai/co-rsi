# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Metered probe Target, isolated from historical component source identities."""

from tests.support.gepa_search import Target


class MeteredProbeTarget(Target):
    metering = "external"
    usage_provider = "test"
    usage_model = "offline"

    def execute(self, snapshot_id, task, *, timeout):
        result = super().execute(snapshot_id, task, timeout=timeout)
        tokens = 70 if task.split == "train" and result["output"] > 0 else 0
        result["token_usage"] = dict(usage=dict(input_tokens=tokens, output_tokens=0))
        return result
