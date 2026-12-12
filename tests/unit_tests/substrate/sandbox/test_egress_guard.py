# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Pure unit tests for egress guard policies, SecretBinding, redaction, and nftables rendering."""

from __future__ import annotations

import base64
import io
import urllib.parse
from email.message import Message
from pathlib import Path

import pytest

from corsi.substrate.sandbox import egress
from corsi.substrate.sandbox.egress import (
    EgressProxyServer,
    ErrEgressBlocked,
    SecretBinding,
    is_blocked_egress_host,
    normalize_fqdn,
    redact_secrets,
    render_nftables_egress_rules,
    strip_cross_origin_headers,
    verify_egress_destination,
)
from corsi.substrate.sandbox.egress import proxy as egress_proxy
from corsi.substrate.sandbox.service_network import service_routes
from corsi.substrate.telemetry.observation_stream import ObservationStream

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  API.OPENAI.COM.  ", "api.openai.com"),
        ("Example.Org", "example.org"),
    ],
)
def test_normalize_fqdn_valid(raw: str, expected: str) -> None:
    assert normalize_fqdn(raw) == expected


@pytest.mark.parametrize("bad", ["", "   ", ".", "api openai.com", "api.openai.com/v1", "*.openai.com"])
def test_normalize_fqdn_rejects_invalid(bad: str) -> None:
    with pytest.raises(ValueError):
        normalize_fqdn(bad)


@pytest.mark.parametrize(
    "blocked",
    [
        "169.254.169.254",
        "100.100.100.100",
        "[fd00:ec2::254]",
        "METADATA.GOOGLE.INTERNAL.",
        "10.0.0.1",
        "fe80::1",
        "0.0.0.0",
        "::ffff:169.254.169.254",
    ],
)
def test_is_blocked_egress_host_imds_rfc1918_and_reserved(blocked: str) -> None:
    assert is_blocked_egress_host(blocked) is True
    assert is_blocked_egress_host(blocked, allow_loopback=True) is True


@pytest.mark.parametrize("loopback", ["127.0.0.1", "[::1]", "LOCALHOST."])
def test_is_blocked_egress_host_loopback_toggle(loopback: str) -> None:
    assert is_blocked_egress_host(loopback, allow_loopback=False) is True
    assert is_blocked_egress_host(loopback, allow_loopback=True) is False
    assert is_blocked_egress_host("api.openai.com") is False


def test_secret_binding_validation_redact_and_nftables() -> None:
    binding = SecretBinding(
        secret_id="openai",
        lower_fqdn="API.OPENAI.COM.",
        scheme_port=("HTTPS", 443),
        inject_target="header",
        secret_value="sk-secret-value-987654",
    )
    assert binding.lower_fqdn == "api.openai.com"
    assert binding.scheme_port == ("https", 443)

    with pytest.raises(ValueError):
        SecretBinding("id", "*.openai.com", ("https", 443), "header", "secret1234")
    with pytest.raises(ValueError):
        SecretBinding("id", "api.openai.com", ("ftp", 21), "header", "secret1234")

    raw_secret = "sk-test+secret/12345"
    url_enc = urllib.parse.quote(raw_secret, safe="")
    b64_enc = base64.b64encode(raw_secret.encode("utf-8")).decode("ascii")
    payload = f"raw={raw_secret} url={url_enc} b64={b64_enc}"
    redacted = redact_secrets(payload, [raw_secret])
    assert redacted == "raw=[REDACTED] url=[REDACTED] b64=[REDACTED]"

    redacted_bytes = redact_secrets(payload.encode("utf-8"), [raw_secret])
    assert isinstance(redacted_bytes, bytes)
    assert b"[REDACTED]" in redacted_bytes and raw_secret.encode("utf-8") not in redacted_bytes

    rules = render_nftables_egress_rules(18080)
    for expected in (
        "policy drop;",
        "udp dport 53 drop",
        "169.254.0.0/16 drop",
        "100.100.100.100 drop",
        "10.0.0.0/8 drop",
        "127.0.0.1 tcp dport 18080 accept",
    ):
        assert expected in rules

    server = EgressProxyServer(bindings=[binding], allowed_domains=["api.openai.com"])
    assert server._binding_map[binding.key()] is binding


@pytest.mark.parametrize(
    "blocked_url",
    [
        "https://169.254.169.254/latest/meta-data/",
        "https://100.100.100.100/latest/meta-data/",
        "https://[fd00:ec2::254]/latest/meta-data/",
        "https://metadata.google.internal/computeMetadata/v1/",
        "https://10.0.0.5/internal",
    ],
)
def test_service_routes_rejects_imds_and_rfc1918(blocked_url: str) -> None:
    with pytest.raises(ValueError):
        service_routes({"svc": blocked_url})


def test_service_routes_allows_loopback_docker_host_and_public_https() -> None:
    routes = service_routes(
        {
            "local_ip": "http://127.0.0.1:8080",
            "local_name": "http://localhost:8081",
            "local_v6": "http://[::1]:8082",
            "docker_host": "http://host.docker.internal:8083",
            "public_api": "https://api.example.com",
        }
    )
    assert routes == {
        "docker_host": (18080, "host.docker.internal", 8083),
        "local_ip": (18081, "127.0.0.1", 8080),
        "local_name": (18082, "localhost", 8081),
        "local_v6": (18083, "::1", 8082),
        "public_api": (18084, "api.example.com", 443),
    }


def test_egress_guard_exports_and_pure_helpers() -> None:
    for symbol in (
        "EgressProxyServer",
        "ErrEgressBlocked",
        "ErrSecretLeak",
        "SecretBinding",
        "is_blocked_egress_host",
        "normalize_fqdn",
        "redact_secrets",
        "render_nftables_egress_rules",
        "strip_cross_origin_headers",
        "verify_egress_destination",
    ):
        assert hasattr(egress, symbol)
        assert hasattr(egress_proxy, symbol)

    assert verify_egress_destination("https://API.EXAMPLE.COM./v1") == ("https", "api.example.com", 443)
    assert verify_egress_destination("http://127.0.0.1:8080/health", allow_loopback=True) == (
        "http",
        "127.0.0.1",
        8080,
    )
    with pytest.raises(ErrEgressBlocked):
        verify_egress_destination("http://169.254.169.254/latest/meta-data/")

    headers = [
        ("Authorization", "Bearer top-secret"),
        ("Cookie", "sid=123"),
        ("Proxy-Authorization", "Basic abc"),
        ("X-Custom", "keep"),
    ]
    assert strip_cross_origin_headers(headers, ("https", "a.example", 443), ("https", "a.example", 443)) == headers
    assert strip_cross_origin_headers(headers, ("https", "a.example", 443), ("https", "b.example", 443)) == [
        ("X-Custom", "keep")
    ]


class _FakeHandler:
    def __init__(self, target_url: str, headers: dict[str, str] | None = None, path: str = "/") -> None:
        msg = Message()
        msg["X-Corsi-Target-Url"] = target_url
        for key, value in (headers or {}).items():
            msg[key] = value
        self.headers = msg
        self.path = path
        self.rfile = io.BytesIO(b"")
        self.wfile = io.BytesIO()
        self.status: int | None = None
        self.response_headers: list[tuple[str, str]] = []

    def send_response(self, status: int) -> None:
        self.status = status

    def send_header(self, key: str, value: str) -> None:
        self.response_headers.append((key, value))

    def end_headers(self) -> None:
        return


def test_proxy_handler_emits_to_observation_stream_without_sockets(tmp_path: Path) -> None:
    secret = "sk-proxy-obs-secret-9999"
    binding = SecretBinding(
        secret_id="tok",
        lower_fqdn="127.0.0.1",
        scheme_port=("http", 18080),
        inject_target="header",
        secret_value=secret,
    )
    obs = ObservationStream(tmp_path / "obs", "run-proxy")
    proxy = EgressProxyServer(
        bindings=[binding],
        allowed_domains=["127.0.0.1"],
        allow_loopback_upstream=True,
        event_log=obs,
    )
    sent_requests: list[dict[str, object]] = []

    def fake_send_upstream_once(**kwargs: object) -> tuple[int, list[tuple[str, str]], bytes]:
        sent_requests.append(dict(kwargs))
        return 200, [("X-Reflected", secret)], f"echo={secret}".encode()

    proxy._send_upstream_once = fake_send_upstream_once  # type: ignore[method-assign]

    ok_handler = _FakeHandler(
        "http://127.0.0.1:18080/v1/chat",
        headers={"X-Corsi-Secret-Id": "tok", "X-Corsi-Command-Id": "cmd-obs-ok"},
    )
    proxy.handle_request(ok_handler, "GET")  # type: ignore[arg-type]
    assert ok_handler.status == 200
    assert ok_handler.wfile.getvalue() == b"echo=[REDACTED]"
    assert dict(ok_handler.response_headers)["X-Reflected"] == "[REDACTED]"
    assert ("Authorization", f"Bearer {secret}") in sent_requests[0]["headers"]  # type: ignore[operator]

    blk_handler = _FakeHandler(
        "http://169.254.169.254/latest/meta-data/",
        headers={"X-Corsi-Command-Id": "cmd-obs-blk"},
    )
    proxy.handle_request(blk_handler, "GET")  # type: ignore[arg-type]
    assert blk_handler.status == 403

    records, _ = obs.read_after(limit=100)
    ok_events = [r for r in records if r.get("command_id") == "cmd-obs-ok"]
    blk_events = [r for r in records if r.get("command_id") == "cmd-obs-blk"]
    assert len(ok_events) == 1 and ok_events[0]["kind"] == "egress_request"
    assert len(blk_events) == 1 and blk_events[0]["kind"] == "egress_blocked"
