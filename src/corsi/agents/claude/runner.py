# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Claude Code using the trusted Messages Broker."""

from corsi.adapters.targets.harness.pinned import PinnedBrokerAdapter
from corsi.agents.claude import release_identity


class ClaudeAdapter(PinnedBrokerAdapter):
    name = "claude"
    wire_api = "messages"
    release_identity = staticmethod(release_identity)
