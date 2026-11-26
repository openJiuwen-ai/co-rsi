# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Generic Codex Worker with Broker isolation and Scope-controlled writeback."""

from corsi.adapters.workers.container import ContainerWorker
from corsi.agents.codex.runner import CodexAdapter


class CodexWorker(ContainerWorker, CodexAdapter):
    worker_label = "Codex"

    def __init__(self, llm_config, **options):
        super().__init__(llm_config, **options)
        if not self.container_image or self.allow_web_search:
            raise ValueError("Codex Worker requires a Broker image and disabled web search")
