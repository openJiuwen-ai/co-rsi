# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Jiuwen transport capabilities and gateway receipts stay separate from native options."""

import pytest

from corsi.adapters.shared.native_options import native_options, normalize_native
from corsi.adapters.workers.client import AgentClient


def test_explicit_physical_cap_is_effective_for_existing_miniagent_gateway():
    from corsi.agents.miniagent.runner import MiniAgentAdapter

    worker = AgentClient.normalize_config(
        dict(model_api="chat_completions", upstream_stream=True, max_turns=1, max_calls=4),
        base_dir=None,
    )
    assert worker["max_calls"] == 4
    target = normalize_native(dict(container_image="fixture:mini", max_calls=4), None)
    adapter = MiniAgentAdapter(dict(model_name="fixture"), **native_options(target))
    assert adapter.max_calls == 4
    with pytest.raises(ValueError, match="managed model gateway"):
        normalize_native(dict(max_calls=4), None)
