# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Trusted usage evidence from a Messages provider response."""

import pytest

from corsi.substrate.sandbox.gateways.messages import MessagesGateway
from tests.support.codex_provider import provider, wire_events


@pytest.mark.parametrize(
    "usage,endpoint",
    [({}, "/tenant/claude/"), ({"output_tokens": 7}, "/tenant/claude/v1/")],
)
def test_messages_requires_final_output_usage(tmp_path, usage, endpoint):
    def answer(http):
        raw = wire_events(
            dict(type="message_start", message=dict(usage=dict(input_tokens=12, output_tokens=0))),
            dict(type="message_delta", delta=dict(stop_reason="end_turn"), usage=usage),
            dict(type="message_stop"),
        )
        http.send_response(200)
        http.send_header("Content-Type", "text/event-stream")
        http.send_header("Content-Length", str(len(raw)))
        http.end_headers()
        http.wfile.write(raw)

    with provider([answer]) as (url, requests):
        base_url = f"{url.removesuffix('/v1')}{endpoint}"
        gateway = MessagesGateway(
            dict(
                llm=dict(model_name="fixture", api_key="fixture", base_url=base_url, max_tokens=16),
                timeout=5,
                max_calls=1,
            ),
            tmp_path / "audit.json",
        )
        status, _ = gateway.invoke(dict(model="fixture", stream=True, messages=[]))

    assert status == 200 and [path for path, _ in requests] == ["/tenant/claude/v1/messages"]
    (record,) = gateway.audit["records"]
    assert record["finish_reason"] == "end_turn"
    if usage:
        assert record["usage"]["completion_tokens"] == usage["output_tokens"]
        assert record["usage"]["total_tokens"] == 19
    else:
        assert record["usage"] is None


def test_claude_wire_uses_broker_model_policy_and_drops_cli_metadata():
    from corsi.substrate.sandbox.gateways.messages import _request_body

    llm = dict(model_name="fixture", max_tokens=64, reasoning_effort="high")
    request = dict(
        model="fixture",
        stream=True,
        messages=[],
        max_tokens=1024,
        thinking={"type": "disabled"},
        output_config={"effort": "low"},
        metadata={"user_id": "local-cli-session"},
        context_management={"edits": []},
    )
    assert _request_body(request, llm, claude=True) == dict(
        model="fixture",
        stream=True,
        messages=[],
        max_tokens=64,
        thinking={"type": "adaptive"},
        output_config={"effort": "high"},
    )
    with pytest.raises(ValueError, match="Invalid Messages request"):
        _request_body(request, llm)
    request["tools"] = [{"name": "search", "type": "web_search_20250305", "input_schema": {}}]
    with pytest.raises(ValueError, match="candidate-defined tool schemas"):
        _request_body(request, llm, claude=True)
