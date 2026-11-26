# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Evaluate a compiled Pi kernel snapshot through the Broker."""

from corsi.adapters.targets.harness.source import NodeSourceTarget
from corsi.agents.pi import materialize_benchmark
from corsi.agents.pi.runner import PiAdapter
from corsi.agents.pi.source import CORE_FILE
from corsi.agents.pi.source.build import candidate_artifact


class PiSourceAdapter(NodeSourceTarget, PiAdapter):
    name = "pi-source"
    core_file = CORE_FILE
    candidate_artifact = staticmethod(candidate_artifact)
    materialize_peripherals = staticmethod(materialize_benchmark)
