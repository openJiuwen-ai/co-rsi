# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Run Dsh using the trusted Broker."""

from corsi.adapters.targets.harness.pinned import PinnedBrokerAdapter
from corsi.agents.dsh import release_identity


class DshAdapter(PinnedBrokerAdapter):
    name = "dsh"
    wire_api = "messages"
    release_identity = staticmethod(release_identity)
