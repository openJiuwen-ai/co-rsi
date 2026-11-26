# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Evaluate a compiled Dsh kernel snapshot through the Broker."""

from corsi.adapters.targets.harness.source import NodeSourceTarget
from corsi.agents.dsh import materialize_benchmark
from corsi.agents.dsh.runner import DshAdapter
from corsi.agents.dsh.source import CORE_FILE
from corsi.agents.dsh.source.build import candidate_artifact


class DshSourceAdapter(NodeSourceTarget, DshAdapter):
    name = "dsh-source"
    core_file = CORE_FILE
    candidate_artifact = staticmethod(candidate_artifact)
    materialize_peripherals = staticmethod(materialize_benchmark)
