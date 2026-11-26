# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""DSH Worker using a private Broker task and checked writeback."""

from corsi.adapters.workers.container import ContainerWorker
from corsi.agents.dsh.runner import DshAdapter


class DshWorker(ContainerWorker, DshAdapter):
    worker_label = "DSH"
