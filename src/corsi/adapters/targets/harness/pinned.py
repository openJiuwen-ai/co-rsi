# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared execution of a pinned Harness release via the Broker."""

import asyncio

from corsi.adapters.targets.harness.broker import run_task
from corsi.substrate.configuration import integer, number, text


class PinnedBrokerAdapter:

    def __init__(self, llm_config, *, timeout, container_image, upstream_stream, max_calls,
                 runtime_identity):
        text(container_image, "container_image")
        number(timeout, "timeout")
        integer(max_calls, "max_calls", 1)
        if upstream_stream is not True or llm_config.get("model_api") != self.wire_api:
            raise ValueError(f"{self.name} requires the Broker streaming {self.wire_api} transport")
        if runtime_identity != self.release_identity():
            raise ValueError(f"Frozen {self.name} runtime identity differs from this CO-RSI release")
        self.llm_config = dict(llm_config)
        self.timeout, self.container_image = timeout, container_image
        self.upstream_stream, self.max_calls = upstream_stream, max_calls
        self.runtime_identity = dict(runtime_identity)

    def run_task(self, materialized_dir, task_prompt, working_dir, ctx=None):
        return asyncio.run(self.arun_task(materialized_dir, task_prompt, working_dir, ctx))

    async def arun_task(self, materialized_dir, task_prompt, working_dir, ctx=None):
        return await run_task(self, materialized_dir, task_prompt, ctx)
