# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Run Pi using the trusted Broker."""

from corsi.adapters.targets.harness.pinned import PinnedBrokerAdapter
from corsi.agents.pi import release_identity


class PiAdapter(PinnedBrokerAdapter):
    name = "pi"
    wire_api = "chat_completions"
    release_identity = staticmethod(release_identity)
