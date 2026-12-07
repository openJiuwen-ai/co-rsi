# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Jiuwen transport capabilities and gateway receipts stay separate from native options."""

from corsi.adapters.shared.harness_options import native_options, normalize_native
from corsi.adapters.workers.client import AgentClient


def test_explicit_physical_cap_is_effective_for_existing_liteagent_gateway():
    from corsi.agents.liteagent.runner import LiteAgentAdapter

    worker = AgentClient.normalize_config(
        dict(model_api="chat_completions", upstream_stream=True, max_turns=1, max_calls=4),
        base_dir=None,
    )
    assert worker["max_calls"] == 4
    target = normalize_native(dict(container_image="fixture:mini", max_calls=4), None)
    adapter = LiteAgentAdapter(dict(model_name="fixture"), **native_options(target))
    assert adapter.max_calls == 4
    direct = normalize_native(dict(max_calls=4), None)
    assert LiteAgentAdapter(dict(model_name="fixture"), **native_options(direct)).max_calls == 4
