# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Stream collection preserves tools, terminal usage, authority and failure visibility."""

import pytest

from corsi.adapters.targets.harness.legacy import SnapshotHarness
from tests.support.gateway_provider import body, call, server
from tests.support.miniagent_http import provider


def test_target_streaming_cannot_bypass_trusted_gateway():
    with pytest.raises(ValueError, match="requires the trusted gateway"):
        SnapshotHarness.normalize_config(
            dict(model_api="chat_completions", upstream_stream=True), base_dir=None
        )


def test_gateway_streams_upstream_but_delivers_standard_completion(tmp_path):
    with provider() as (llm, requests), server(tmp_path, llm) as (gateway, url):
        gateway.config["upstream_stream"] = True
        result = call(url, body())
        assert result["choices"][0]["message"]["content"] == "42"
        assert result["usage"]["total_tokens"] == 6
        assert requests[0]["stream"] and requests[0]["stream_options"] == dict(include_usage=True)
        assert gateway.audit["records"][0]["response_mode"] == "sse"
        assert not gateway.audit["stopped"]
