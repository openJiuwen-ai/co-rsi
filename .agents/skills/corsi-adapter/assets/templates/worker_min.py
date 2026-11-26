# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Deterministic Worker for offline integration, never a live model fallback."""

from types import SimpleNamespace

from corsi.substrate.configuration import fields


class MinimalWorker:
    retry_safe = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    async def invoke(self, *, messages):
        return SimpleNamespace(
            content='{"operations": []}',
            response_model="offline",
            usage_metadata={"input_tokens": 0, "output_tokens": 0},
        )
