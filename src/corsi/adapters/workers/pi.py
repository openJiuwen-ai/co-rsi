# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Pi CLI Worker with Broker supervision and Scope-controlled writes."""

from corsi.adapters.workers.container import ContainerWorker
from corsi.agents.pi.runner import PiAdapter


class PiWorker(ContainerWorker, PiAdapter):
    worker_label = "Pi"
