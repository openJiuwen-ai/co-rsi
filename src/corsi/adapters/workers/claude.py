# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Claude Code Worker with shared Broker supervision and Scope checks."""

from corsi.adapters.workers.container import ContainerWorker
from corsi.agents.claude.runner import ClaudeAdapter


class ClaudeWorker(ContainerWorker, ClaudeAdapter):
    worker_label = "Claude Code"
