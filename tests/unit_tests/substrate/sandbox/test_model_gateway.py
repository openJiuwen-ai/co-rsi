# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""External request authority, independent of candidate traces and preferences."""

import http.client
import json
import urllib.request

import pytest

from corsi.substrate.sandbox.gateways.chat import Gateway
from tests.support.gateway_provider import body, call, server
from tests.support.replay import Cassette, Interaction, replay_server


def _chat_replay(tmp_path, transform=None, *, count=1, name="chat.jsonl"):
    answer = {
        "id": "local-test",
        "object": "chat.completion",
        "created": 1,
        "model": "local-test",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": "42"}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 4, "completion_tokens": 2, "total_tokens": 6},
    }
    if transform is not None:
        transform(answer)
    cassette = Cassette(
        protocol="chat",
        interactions=[
            Interaction(
                index=idx,
                request={"method": "POST", "path": "/v1/chat/completions", "query": {}, "headers": {}, "body": {}},
                response={"status": 200, "headers": {"content-type": "application/json"}, "body_json": answer},
            )
            for idx in range(count)
        ],
    )
    path = tmp_path / name
    cassette.save(path)
    return replay_server(path, mode="replay")


@pytest.mark.parametrize(
    "fault,kind,stage,network_error",
    [
        ("timeout", "timeout", "response_headers", "timeout"),
        ("connection", "transport", "request", "connection_refused"),
        ("json", "invalid_json", "response_json", None),
    ],
)
def test_transport_diagnostics_are_safe_and_usage_remains_unknown(
    tmp_path, monkeypatch, fault, kind, stage, network_error
):
    secret = "gateway-diagnostic-secret"

    class Response:
        status = 200

        @staticmethod
        def read(limit):
            return ("not JSON " + secret).encode()

    class Connection:
        def __init__(self, *args, **kwargs):
            pass

        @staticmethod
        def request(*args):
            if fault == "connection":
                raise ConnectionRefusedError(111, secret)

        @staticmethod
        def getresponse():
            if fault == "timeout":
                raise TimeoutError(secret)
            return Response()

        def close(self):
            pass

    monkeypatch.setattr(http.client, "HTTPConnection", Connection)
    gateway = Gateway(
        dict(
            llm=dict(
                model_name="fixed",
                max_tokens=512,
                api_key=secret,
                base_url="http://unused.invalid/v1",
            ),
            max_calls=3,
            timeout=10,
        ),
        tmp_path / "audit.json",
    )
    status, response = gateway.invoke(body())
    record = gateway.audit["records"][0]
    assert status == 502 and gateway.audit["stopped"]
    assert record["usage"] is None and record["error_kind"] == kind and record["error_stage"] == stage
    assert record["elapsed_ms"] >= 0
    assert record.get("network_error_type") == network_error
    if fault == "connection":
        assert record["network_errno"] == 111
    if fault == "json":
        assert record["status_code"] == 200
    assert secret not in json.dumps(gateway.audit) and secret.encode() not in response
    with pytest.raises(ValueError):
        gateway.invoke(body())
    assert len(gateway.audit["records"]) == 1


def test_gateway_forces_model_options_meters_and_caps_requests(tmp_path):
    with _chat_replay(tmp_path) as upstream, server(tmp_path, upstream.llm_config()) as (gateway, url):
        llm = upstream.llm_config()
        call(url, body())
        assert len(upstream.requests) == 1
        sent = upstream.requests[0]["body"]
        assert sent["model"] == "fixed-task" and sent["max_tokens"] == 512
        assert sent["reasoning_effort"] == "high"
        with pytest.raises(urllib.error.HTTPError) as error:
            call(url, body())
        assert error.value.code == 403 and len(upstream.requests) == 1
        audit = json.loads((tmp_path / "audit.json").read_bytes())
        assert audit["records"][0]["usage"] == dict(prompt_tokens=4, completion_tokens=2, total_tokens=6)
        assert audit["violations"] and audit["stopped"]
        assert llm["api_key"] not in json.dumps(audit)


def test_provider_failure_stops_even_if_candidate_ignores_it(tmp_path):
    def transform(response):
        response["choices"][0]["finish_reason"] = "content_filter"

    with (
        _chat_replay(tmp_path, transform=transform) as upstream,
        server(tmp_path, upstream.llm_config(), max_calls=3) as (gateway, url),
    ):
        call(url, body())
        with pytest.raises(urllib.error.HTTPError):
            call(url, body())
        assert len(upstream.requests) == 1 and gateway.audit["records"][0]["error"]


@pytest.mark.parametrize(
    "reason,error",
    [
        ("unknown", "Model generation did not complete: unknown"),
        ("tool_calls", "Model finish reason contradicts completion"),
    ],
)
def test_gateway_rejects_invalid_terminal_with_unknown_usage(tmp_path, reason, error):
    def transform(response):
        response["choices"][0]["finish_reason"] = reason

    with _chat_replay(tmp_path, transform=transform) as upstream:
        gateway = Gateway(
            dict(llm=upstream.llm_config(), role="target", max_calls=2, timeout=5),
            tmp_path / "audit.json",
        )
        status, _ = gateway.invoke(body())

    assert status == 502 and gateway.audit["stopped"]
    assert len(upstream.requests) == 1
    (record,) = gateway.audit["records"]
    assert record["finish_reason"] == reason and record["error"] == error
    assert record["usage"]["total_tokens"] == 6
    assert record["terminal_usage"] is False


@pytest.mark.parametrize("data", [body(stream=True), body(base_url="http://outside")])
def test_unmetered_paths_and_request_modes_denied(tmp_path, data):
    with _chat_replay(tmp_path) as upstream, server(tmp_path, upstream.llm_config()) as (gateway, url):
        with pytest.raises(urllib.error.HTTPError):
            call(url, data)
        assert not upstream.requests and gateway.audit["violations"]


def test_shared_missing_usage_warns_without_resetting_call_limit(tmp_path):
    def transform(response):
        response.pop("usage")

    with (
        _chat_replay(tmp_path, transform=transform, count=2) as upstream,
        server(tmp_path, upstream.llm_config(), max_calls=2, warn_unknown_usage=True) as (gateway, url),
    ):
        call(url, body())
        call(url, body())
        assert len(upstream.requests) == 2 and not gateway.audit["stopped"]
        assert all(
            row["warning"] == "usage_unknown" and row["usage"] is None and row["error"] is None
            for row in gateway.audit["records"]
        )
        with pytest.raises(urllib.error.HTTPError):
            call(url, body())
        assert len(upstream.requests) == 2


def test_c_gateway_preserves_strict_unknown_usage_policy(tmp_path):
    def transform(response):
        response.pop("usage")

    with (
        _chat_replay(tmp_path, transform=transform) as upstream,
        server(tmp_path, upstream.llm_config(), max_calls=2) as (gateway, url),
    ):
        call(url, body())
        assert gateway.audit["stopped"]
        assert gateway.audit["records"][0]["usage"] is None
        with pytest.raises(urllib.error.HTTPError):
            call(url, body())
        assert len(upstream.requests) == 1
