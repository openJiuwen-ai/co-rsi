# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Behavior evidence for registered Codex resources, subprocess and Responses wire."""

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler

import pytest

from corsi.agents.codex import materialize_benchmark
from corsi.agents.codex.runner import CodexAdapter
from corsi.substrate.sandbox.gateways.chat import handler
from corsi.substrate.sandbox.gateways.responses import ResponsesGateway
from tests.support.codex_provider import events, provider, serve, wire_events


def received_events(response):
    return [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]


def test_responses_tool_roundtrip_through_gateway(tmp_path):
    pytest.importorskip("openai_codex")
    source = materialize_benchmark(tmp_path / "source")
    (source / "AGENTS.md").write_text("VERSIONED_CODEX_INSTRUCTION")
    working = tmp_path / "task"
    working.mkdir()
    (working / "probe.txt").write_text("LOCAL_TOOL_EVIDENCE_731")
    with provider(
        [
            events(call=("exec_command", {"cmd": "cat probe.txt", "max_output_tokens": 1000})),
            events("LOCAL_TOOL_EVIDENCE_731"),
        ]
    ) as (url, requests):
        gateway = ResponsesGateway(
            dict(
                llm=dict(
                    model_name="DeepSeek-test",
                    api_key="private-test-key",
                    base_url=url,
                    max_tokens=2048,
                    reasoning_effort="high",
                ),
                max_calls=3,
                timeout=10,
                downstream_sse=True,
            ),
            tmp_path / "audit.json",
        )
        with serve(handler(gateway)) as routed:
            answer, steps, _, error = CodexAdapter(
                dict(model_name="DeepSeek-test", api_key="placeholder", base_url=routed),
                timeout=20,
                _isolated_task=True,
            ).run_task(source, "Read probe.txt with a tool and answer.", working)
        assert error is None, (error, steps)
        assert answer == "LOCAL_TOOL_EVIDENCE_731"
        assert [path for path, _ in requests] == ["/v1/responses", "/v1/responses"]
        assert "VERSIONED_CODEX_INSTRUCTION" in json.dumps(requests[0][1])
        returned = [v for v in requests[1][1]["input"] if v.get("type") == "function_call_output"]
        assert returned and "LOCAL_TOOL_EVIDENCE_731" in json.dumps(returned)
        assert all(r["usage"]["total_tokens"] == 23 and r["terminal_usage"] for r in gateway.audit["records"])
        assert all(r[1]["max_output_tokens"] == 2048 for r in requests)
        assert all(r[1]["model"] == "DeepSeek-test" for r in requests)


def test_gateway_passes_tool_events_in_order(tmp_path):
    import httpx

    original = [
        json.loads(line[6:])
        for line in events(call=("exec_command", {"cmd": "pwd"})).splitlines()
        if line.startswith(b"data: ")
    ]
    original.insert(
        1,
        dict(
            type="response.function_call_arguments.delta",
            item_id="fc_test",
            output_index=0,
            delta='{"cmd":"pwd"}',
        ),
    )
    request = dict(
        input=[],
        stream=True,
        tools=[
            dict(
                type="function",
                name="exec_command",
                parameters=dict(type="object", properties={"cmd": dict(type="string")}),
            )
        ],
        client_metadata={"fixture": "pass-through"},
        model="candidate-model",
        max_output_tokens=1,
    )
    with provider([wire_events(*original)]) as (url, requests):
        gateway = ResponsesGateway(
            dict(
                llm=dict(model_name="test", api_key="fixture", base_url=url, max_tokens=128),
                max_calls=3,
                timeout=5,
                downstream_sse=True,
            ),
            tmp_path / "audit",
        )
        with serve(handler(gateway)) as routed:
            response = httpx.post(f"{routed}/responses", json=request, timeout=10)
        assert response.status_code == 200 and received_events(response) == original
        (sent,) = requests
        assert sent == (
            "/v1/responses",
            dict(request, model="test", max_output_tokens=128, reasoning={}),
        )
        (record,) = json.loads(gateway.audit_path.read_bytes())["records"]
        assert record["error"] is None and record["usage"]["total_tokens"] == 23


@pytest.mark.parametrize("tool_type", ["web_search", "web_search_preview"])
def test_gateway_search_requires_experiment_opt_in(tmp_path, tool_type):
    with provider([events()]) as (url, requests):
        config = dict(
            llm=dict(model_name="test", api_key="fixture", base_url=url, max_tokens=128),
            max_calls=3,
            timeout=5,
        )
        gateway = ResponsesGateway(config, tmp_path / "denied-audit")
        request = dict(input=[], stream=True, tools=[dict(type=tool_type)])
        with pytest.raises(ValueError, match="disabled by experiment policy"):
            gateway.invoke(request)
        assert requests == []
        allowed = ResponsesGateway(dict(config, allow_web_search=True), tmp_path / "allowed-audit")
        status, _ = allowed.invoke(request)
        assert status == 200 and len(requests) == 1
        assert requests[0][1]["tools"] == request["tools"]


@pytest.mark.parametrize(
    "kind,details",
    [
        ("response.failed", dict(error=dict(code="invalid_prompt", message="fixture error"))),
        ("response.incomplete", dict(incomplete_details=dict(reason="max_output_tokens"))),
    ],
)
def test_gateway_preserves_failure_terminal_and_usage(tmp_path, kind, details):
    import httpx

    terminal = dict(
        type=kind,
        response=dict(
            id="resp_terminal",
            status=kind.split(".")[1],
            usage=dict(input_tokens=7, output_tokens=2, total_tokens=9),
            **details,
        ),
    )
    raw = b"data: " + json.dumps(terminal).encode() + b"\n\n"
    with provider([raw]) as (url, requests):
        gateway = ResponsesGateway(
            dict(
                llm=dict(model_name="test", api_key="fixture", base_url=url, max_tokens=128),
                max_calls=3,
                timeout=5,
                downstream_sse=True,
            ),
            tmp_path / "audit",
        )
        with serve(handler(gateway)) as routed:
            response = httpx.post(f"{routed}/responses", json=dict(input=[], stream=True), timeout=10)
        assert response.status_code == 200
        assert received_events(response) == [terminal]
        assert requests == [
            (
                "/v1/responses",
                dict(input=[], stream=True, model="test", max_output_tokens=128, reasoning={}),
            )
        ]
        record = gateway.audit["records"][0]
        assert record["error"] and record["terminal_type"] == kind
        assert record["usage"]["total_tokens"] == 9 and record["terminal_usage"]
        assert_stopped_with_saved_audit(gateway)
        if kind == "response.incomplete":
            assert record["finish_reason"] == "max_output_tokens"


@pytest.mark.parametrize("upstream_status", [307, 401, 429, 502, 503])
def test_gateway_preserves_non_success_http_status_without_retry_or_redirect(tmp_path, upstream_status):
    import httpx

    def rejected(http):
        http.send_response(upstream_status)
        if upstream_status == 307:
            http.send_header("Location", "/v1/redirected")
        http.send_header("Content-Length", "15")
        http.end_headers()
        http.wfile.write(b"private details")

    with provider([rejected]) as (url, requests):
        gateway = ResponsesGateway(
            dict(
                llm=dict(model_name="test", api_key="fixture", base_url=url, max_tokens=128),
                max_calls=3,
                timeout=5,
                downstream_sse=True,
            ),
            tmp_path / "audit",
        )
        with serve(handler(gateway)) as routed:
            response = httpx.post(f"{routed}/responses", json=dict(input=[], stream=True), timeout=10)
        assert response.status_code == upstream_status
        assert response.json() == {"error": {"message": "Upstream model request failed"}}
        assert [path for path, _ in requests] == ["/v1/responses"]
        (record,) = json.loads(gateway.audit_path.read_bytes())["records"]
        assert record["status_code"] == upstream_status
        assert record["error"] == f"Model HTTP {upstream_status}" and record["terminal_usage"] is False
        assert record["usage"] is None
        assert_stopped_with_saved_audit(gateway)
        assert len(requests) == 1


@pytest.mark.parametrize("phase", ["headers", "partial_event"])
def test_gateway_stop_interrupts_upstream_and_publishes_audit(tmp_path, phase):
    ready, release = threading.Event(), threading.Event()

    def stall(http):
        if phase == "partial_event":
            http.send_response(200)
            http.send_header("Content-Type", "text/event-stream")
            http.end_headers()
            http.wfile.write(b'data: {"type":"response.')
            http.wfile.flush()
        ready.set()
        release.wait(8)

    with provider([stall]) as (url, requests), ThreadPoolExecutor(max_workers=1) as executor:
        gateway = ResponsesGateway(
            dict(
                llm=dict(model_name="test", api_key="fixture", base_url=url, max_tokens=128),
                max_calls=3,
                timeout=8,
            ),
            tmp_path / "audit",
        )
        future = executor.submit(gateway.invoke, dict(input=[], stream=True))
        try:
            assert ready.wait(3)
            started = time.monotonic()
            audit = gateway.settle(0)
            assert future.result(timeout=2)[0] == 502
            assert time.monotonic() - started < 2
            assert [path for path, _ in requests] == ["/v1/responses"]
            assert audit == json.loads(gateway.audit_path.read_bytes())
            assert not audit["settlement_complete"] and audit["settlement_pending"] == 1
            (record,) = audit["records"]
            assert record["usage"] is None and record["error_kind"] == "unsettled"
        finally:
            release.set()


def test_gateway_total_deadline_even_when_bytes_keep_arriving(tmp_path):
    release = threading.Event()

    def trickle(http):
        http.send_response(200)
        http.send_header("Content-Type", "text/event-stream")
        http.end_headers()
        try:
            while not release.wait(0.04):
                http.wfile.write(b"x")
                http.wfile.flush()
        except OSError:
            pass

    with provider([trickle]) as (url, requests), ThreadPoolExecutor(max_workers=1) as executor:
        gateway = ResponsesGateway(
            dict(
                llm=dict(model_name="test", api_key="fixture", base_url=url, max_tokens=128),
                max_calls=3,
                timeout=0.5,
            ),
            tmp_path / "audit",
        )
        started = time.monotonic()
        future = executor.submit(gateway.invoke, dict(input=[], stream=True))
        try:
            assert future.result(timeout=2)[0] == 502
            assert 0.35 <= time.monotonic() - started < 2
            assert [path for path, _ in requests] == ["/v1/responses"]
            (record,) = json.loads(gateway.audit_path.read_bytes())["records"]
            assert record["error_type"] == "TimeoutError" and record["usage"] is None
        finally:
            release.set()


@pytest.mark.parametrize("raw", [b": " + b"x" * 128 + b"\n", b": keepalive\n" * 80])
def test_gateway_enforces_sse_line_and_total_bounds(tmp_path, monkeypatch, raw):
    monkeypatch.setattr("corsi.substrate.sandbox.gateways.responses.LIMIT", 96)
    with provider([raw]) as (url, requests):
        gateway = ResponsesGateway(
            dict(
                llm=dict(model_name="test", api_key="fixture", base_url=url, max_tokens=128),
                max_calls=3,
                timeout=5,
            ),
            tmp_path / "audit",
        )
        assert gateway.invoke(dict(input=[], stream=True))[0] == 502
        assert [path for path, _ in requests] == ["/v1/responses"]
        (record,) = json.loads(gateway.audit_path.read_bytes())["records"]
        assert record["error_type"] == "ValueError" and record["usage"] is None


@pytest.mark.parametrize(
    "failure,expected_error",
    [
        ("ConnectTimeout", "APITimeoutError"),
        ("ConnectError", "APIConnectionError"),
    ],
)
def test_transport_failure_stops_before_reconnect(tmp_path, monkeypatch, failure, expected_error):
    import httpx2

    connections = []

    async def fail_connect(self, request):
        connections.append(request)
        raise getattr(httpx2, failure)("synthetic transport failure", request=request)

    monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", fail_connect)
    gateway = ResponsesGateway(
        dict(
            llm=dict(
                model_name="test",
                api_key="fixture",
                base_url="http://unused.invalid/v1",
                max_tokens=128,
            ),
            max_calls=3,
            timeout=5,
        ),
        tmp_path / "audit.json",
    )
    status, _ = gateway.invoke(dict(input=[], stream=True))
    assert status == 502 and gateway.audit["records"][0]["error_type"] == expected_error
    with pytest.raises(ValueError, match="gateway stopped"):
        gateway.invoke(dict(input=[], stream=True))
    assert gateway.audit["stopped"] and len(connections) == 1


def assert_stopped_with_saved_audit(gateway):
    before = json.loads(gateway.audit_path.read_bytes())
    assert before["stopped"] and gateway.audit["stopped"]
    with pytest.raises(ValueError, match="gateway stopped"):
        gateway.invoke(dict(input=[], stream=True))
    assert json.loads(gateway.audit_path.read_bytes())["records"] == before["records"]
    assert gateway.audit["records"] == before["records"]


@pytest.mark.parametrize(
    "fault",
    ["missing_usage", "invalid_usage", "truncated", "invalid_json", "content_type"],
)
def test_failed_request_stops_dispatch_and_preserves_audit(tmp_path, fault):
    requests = []
    raw = events()
    if fault == "missing_usage":
        raw = b'data: {"type":"response.completed","response":{"id":"test","status":"completed"}}\n\n'
    elif fault == "invalid_usage":
        raw = raw.replace(b'"total_tokens": 23', b'"total_tokens": 24')
    elif fault == "truncated":
        raw = b'data: {"type":"response.created"}\n\n'
    elif fault == "invalid_json":
        raw = b"data: not-json\n\n"

    class Model(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):  # noqa: N802
            requests.append(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(200)
            self.send_header(
                "Content-Type",
                "application/json" if fault == "content_type" else "text/event-stream",
            )
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    audit_path = tmp_path / "audit.json"
    with serve(Model) as url:
        gateway = ResponsesGateway(
            dict(
                llm=dict(model_name="test", api_key="fixture", base_url=url, max_tokens=128),
                max_calls=3,
                timeout=5,
            ),
            audit_path,
        )
        status, _ = gateway.invoke(dict(input=[], stream=True))
        (record,) = json.loads(audit_path.read_bytes())["records"]
        assert status == 502 and record["error"]
        assert record["usage"] is None and not record.get("terminal_usage")
        assert_stopped_with_saved_audit(gateway)
        assert len(requests) == 1


def test_unexplained_contradictory_terminal_retains_bill_without_output_limit(tmp_path):
    terminal = dict(
        type="response.completed",
        response=dict(
            id="test",
            status="incomplete",
            incomplete_details=None,
            usage=dict(input_tokens=20, output_tokens=3, total_tokens=23),
        ),
    )
    with provider([wire_events(terminal)]) as (url, requests):
        gateway = ResponsesGateway(
            dict(
                llm=dict(model_name="test", api_key="fixture", base_url=url, max_tokens=16),
                max_calls=3,
                timeout=5,
            ),
            tmp_path / "audit.json",
        )
        status, response = gateway.invoke(dict(input=[], stream=True))
        assert status == 200
        assert json.loads(response)["type"] == "response.failed"
        status, response = gateway.invoke(dict(input=[], stream=True))
        assert status == 400 and json.loads(response)["error"]["code"] == "upstream_protocol_error"
        (record,) = gateway.audit["records"]
        assert record["finish_reason"] == "upstream_protocol_error"
        assert record["response_status"] == "incomplete" and record["incomplete_details"] is None
        assert record["usage"]["total_tokens"] == 23
        assert gateway.audit["stopped"] and json.loads(gateway.audit_path.read_bytes())["records"] == [record]
        assert len(requests) == 1


def test_named_responses_role_routes_effective_model_and_sampling(tmp_path):
    with provider([events("role reply")]) as (url, requests):
        gateway = ResponsesGateway(
            dict(
                llm=dict(model_name="default", api_key="main", base_url=url, max_tokens=64),
                max_calls=1,
                timeout=5,
                model_roles={"researcher": dict(upstream="research", temperature=0.25)},
                role_upstreams={
                    "research": dict(
                        model_name="research-alt",
                        api_key="research",
                        base_url=url,
                        max_tokens=16,
                    )
                },
            ),
            tmp_path / "audit.json",
        )
        status, _ = gateway.invoke_role(
            "researcher",
            dict(model="default", input=[], stream=True, temperature=1.0),
        )
    assert status == 200
    ((path, body),) = requests
    assert path == "/v1/responses"
    assert (body["model"], body["temperature"], body["max_output_tokens"]) == (
        "research-alt",
        0.25,
        16,
    )
    assert gateway.audit["records"][0]["request_policy"]["upstream"] == "research"
