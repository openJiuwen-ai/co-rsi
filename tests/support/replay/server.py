# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Local HTTP/SSE replay proxy supporting deterministic replay and recording."""

from __future__ import annotations

import base64
import http.client
import json
import os
import threading
from collections.abc import Collection, Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from tests.support.replay.cassette import (
    DEFAULT_IGNORE_FIELDS,
    Cassette,
    CassetteMissError,
    Interaction,
    normalize_body_key,
    scrub_headers,
    split_sse_frames,
)

VALID_MODES = frozenset({"replay", "record", "rewrite"})


def _is_ci_environment() -> bool:
    return os.environ.get("CI", "").strip().lower() in {"1", "true", "yes"}


def _decode_request_body(raw: bytes, content_type: str) -> Any:
    if not raw:
        return None
    if "json" in content_type.lower() or raw.lstrip().startswith((b"{", b"[")):
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            pass
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return {"_body_b64": base64.b64encode(raw).decode("ascii")}


def _encode_response_record(status: int, headers: dict[str, str], raw: bytes) -> dict[str, Any]:
    content_type = headers.get("content-type", "")
    record: dict[str, Any] = {"status": status, "headers": headers}
    if "text/event-stream" in content_type.lower():
        record["sse_chunks"] = split_sse_frames(raw)
        return record
    if "json" in content_type.lower() or raw.lstrip().startswith((b"{", b"[")):
        try:
            record["body_json"] = json.loads(raw.decode("utf-8"))
            return record
        except (UnicodeDecodeError, json.JSONDecodeError):
            pass
    try:
        record["body_text"] = raw.decode("utf-8")
    except UnicodeDecodeError:
        record["body_b64"] = base64.b64encode(raw).decode("ascii")
    return record


def _paths_match(expected: str, actual: str) -> bool:
    if expected == actual:
        return True
    return actual.endswith(expected) if expected.startswith("/") else False


class ReplayServer:
    """In-process local HTTP/SSE replay and recording endpoint."""

    def __init__(
        self,
        cassette_path: Path | str,
        *,
        mode: str | None = None,
        upstream_url: str | None = None,
        upstream_headers: dict[str, str] | None = None,
        match_mode: str = "sequence",
        ignore_fields: Collection[str] | None = None,
        faults: dict[int, dict[str, Any]] | None = None,
        protocol: str = "http",
        model: str = "replay-fixture",
        description: str = "",
        host: str = "127.0.0.1",
    ) -> None:
        self.cassette_path = Path(cassette_path)
        self.mode = mode or os.environ.get("CORSI_REPLAY_MODE", "replay")
        if self.mode not in VALID_MODES:
            raise ValueError(f"Unsupported replay mode {self.mode!r}; expected one of {sorted(VALID_MODES)}")
        if _is_ci_environment() and self.mode != "replay":
            raise RuntimeError("CORSI_REPLAY_MODE must be 'replay' in CI")
        if self.mode in {"record", "rewrite"} and not upstream_url:
            raise ValueError(f"Mode {self.mode!r} requires upstream_url")
        if match_mode not in {"sequence", "key"}:
            raise ValueError(f"Unsupported match_mode {match_mode!r}")

        self.upstream_url = upstream_url
        self.upstream_headers = dict(upstream_headers or {})
        self.match_mode = match_mode
        self.ignore_fields = frozenset(DEFAULT_IGNORE_FIELDS if ignore_fields is None else ignore_fields)
        self.faults = dict(faults or {})
        self.host = host

        self.requests: list[dict[str, Any]] = []
        self.errors: list[BaseException] = []
        self._lock = threading.Lock()
        self._call_index = 0
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

        if self.mode == "replay":
            self.cassette = Cassette.load(self.cassette_path)
            self._unused = list(self.cassette.interactions)
        elif self.mode == "record" and self.cassette_path.is_file():
            self.cassette = Cassette.load(self.cassette_path)
            self._unused = []
        else:
            self.cassette = Cassette(protocol=protocol, model=model, description=description)
            self._unused = []

    @property
    def root_url(self) -> str:
        """Base HTTP URL without /v1 suffix."""
        if self._server is None:
            raise RuntimeError("ReplayServer is not started")
        return f"http://{self.host}:{self._server.server_port}"

    @property
    def base_url(self) -> str:
        """OpenAI/Anthropic-compatible base URL ending in /v1."""
        return f"{self.root_url}/v1"

    def llm_config(self, *, model_name: str | None = None, max_tokens: int = 128, **extra: Any) -> dict[str, Any]:
        """Build a standard gateway/agent llm configuration pointing at this server."""
        return {
            "api_key": "replay-fixture-key",
            "base_url": self.base_url,
            "model_name": model_name or self.cassette.model or "replay-fixture",
            "max_tokens": max_tokens,
            **extra,
        }

    def start(self) -> ReplayServer:
        """Bind an ephemeral local port and begin serving requests."""
        parent = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_: Any) -> None:
                pass

            def _handle_request(self) -> None:
                length = int(self.headers.get("Content-Length") or "0")
                raw_body = self.rfile.read(length) if length > 0 else b""
                parsed = urlsplit(self.path)
                query = {
                    key: values if len(values) > 1 else values[0]
                    for key, values in parse_qs(parsed.query).items()
                }
                req_record = {
                    "method": self.command,
                    "path": parsed.path,
                    "query": query,
                    "headers": {k.lower(): v for k, v in self.headers.items()},
                    "body": _decode_request_body(raw_body, self.headers.get("Content-Type", "")),
                }
                parent._dispatch(self, req_record, raw_body)

            def do_GET(self) -> None:  # noqa: N802
                self._handle_request()

            def do_POST(self) -> None:  # noqa: N802
                self._handle_request()

            def do_PUT(self) -> None:  # noqa: N802
                self._handle_request()

            def do_DELETE(self) -> None:  # noqa: N802
                self._handle_request()

        self._server = ThreadingHTTPServer((self.host, 0), Handler)
        self._thread = threading.Thread(
            target=self._server.serve_forever,
            kwargs={"poll_interval": 0.01},
            daemon=True,
        )
        self._thread.start()
        return self

    def close(self) -> None:
        """Stop the local server and persist newly recorded cassettes."""
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None
        if self.mode in {"record", "rewrite"}:
            self.cassette.save(self.cassette_path)

    def _send_json_error(self, handler: BaseHTTPRequestHandler, status: int, body: Any) -> None:
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
        handler.send_response(status)
        handler.send_header("Content-Type", "application/json")
        handler.send_header("Content-Length", str(len(payload)))
        handler.end_headers()
        try:
            handler.wfile.write(payload)
            handler.wfile.flush()
        except BrokenPipeError:
            pass

    def _send_interaction(self, handler: BaseHTTPRequestHandler, interaction: Interaction) -> None:
        resp = interaction.response
        status = int(resp["status"])
        headers = {k: v for k, v in resp.get("headers", {}).items() if k.lower() != "content-length"}
        if "sse_chunks" in resp:
            headers.setdefault("content-type", "text/event-stream")
            raw = "".join(resp["sse_chunks"]).encode("utf-8")
            handler.send_response(status)
            for key, value in headers.items():
                handler.send_header(key, value)
            handler.send_header("Content-Length", str(len(raw)))
            handler.end_headers()
            try:
                for chunk in resp["sse_chunks"]:
                    handler.wfile.write(chunk.encode("utf-8"))
                    handler.wfile.flush()
            except BrokenPipeError:
                pass
            return

        payload = interaction.response_bytes()
        handler.send_response(status)
        if "body_json" in resp:
            headers.setdefault("content-type", "application/json")
        for key, value in headers.items():
            handler.send_header(key, value)
        handler.send_header("Content-Length", str(len(payload)))
        handler.end_headers()
        try:
            handler.wfile.write(payload)
            handler.wfile.flush()
        except BrokenPipeError:
            pass

    def _pop_matching_interaction(self, req_record: dict[str, Any]) -> Interaction:
        if not self._unused:
            raise CassetteMissError(
                f"Cassette exhausted on {req_record['method']} {req_record['path']} "
                f"(recorded={len(self.cassette.interactions)})"
            )
        if self.match_mode == "sequence":
            candidate = self._unused[0]
            exp_req = candidate.request
            if exp_req["method"] != req_record["method"] or not _paths_match(exp_req["path"], req_record["path"]):
                raise CassetteMissError(
                    f"Sequence mismatch at index {candidate.index}: expected {exp_req['method']} {exp_req['path']}, "
                    f"got {req_record['method']} {req_record['path']}"
                )
            self._unused.pop(0)
            return candidate

        incoming_key = normalize_body_key(req_record.get("body"), self.ignore_fields)
        for idx, candidate in enumerate(self._unused):
            exp_req = candidate.request
            same_route = exp_req["method"] == req_record["method"] and _paths_match(exp_req["path"], req_record["path"])
            if not same_route:
                continue
            if normalize_body_key(exp_req.get("body"), self.ignore_fields) == incoming_key:
                self._unused.pop(idx)
                return candidate
        raise CassetteMissError(
            f"No unconsumed interaction matched key for {req_record['method']} {req_record['path']}"
        )

    def _forward_and_record(
        self,
        handler: BaseHTTPRequestHandler,
        req_record: dict[str, Any],
        raw_body: bytes,
    ) -> None:
        assert self.upstream_url is not None
        base = urlsplit(self.upstream_url)
        conn_cls = http.client.HTTPSConnection if base.scheme == "https" else http.client.HTTPConnection
        base_path = base.path.rstrip("/")
        target_path = handler.path
        if base_path and not target_path.startswith(base_path + "/") and target_path != base_path:
            target_path = f"{base_path}{target_path}"

        fwd_headers = {
            k: v
            for k, v in handler.headers.items()
            if k.lower() not in {"host", "content-length", "accept-encoding", "connection"}
        }
        fwd_headers.update(self.upstream_headers)
        if raw_body:
            fwd_headers["Content-Length"] = str(len(raw_body))

        conn = conn_cls(base.hostname, base.port, timeout=60)
        try:
            conn.request(handler.command, target_path, raw_body or None, fwd_headers)
            upstream_resp = conn.getresponse()
            resp_headers = scrub_headers(dict(upstream_resp.getheaders()))
            raw_resp = upstream_resp.read()
            status = upstream_resp.status
        finally:
            conn.close()

        interaction = Interaction(
            index=len(self.cassette.interactions),
            request=req_record,
            response=_encode_response_record(status, resp_headers, raw_resp),
        ).scrubbed()
        with self._lock:
            self.cassette.interactions.append(interaction)
        self._send_interaction(handler, interaction)

    def _dispatch(self, handler: BaseHTTPRequestHandler, req_record: dict[str, Any], raw_body: bytes) -> None:
        with self._lock:
            call_idx = self._call_index
            self._call_index += 1
            self.requests.append(req_record)
            fault = self.faults.get(call_idx)

        if fault is not None:
            if fault.get("disconnect"):
                handler.close_connection = True
                return
            status = int(fault.get("status", 500))
            body = fault.get("body", {"error": {"message": "injected replay fault", "type": "server_error"}})
            self._send_json_error(handler, status, body)
            return

        if self.mode in {"record", "rewrite"}:
            self._forward_and_record(handler, req_record, raw_body)
            return

        with self._lock:
            try:
                interaction = self._pop_matching_interaction(req_record)
            except CassetteMissError as exc:
                self.errors.append(exc)
                interaction = None

        if interaction is None:
            self._send_json_error(
                handler,
                500,
                {"error": {"message": "cassette miss", "type": "replay_error"}},
            )
            return
        self._send_interaction(handler, interaction)


@contextmanager
def replay_server(
    cassette_path: Path | str,
    *,
    mode: str | None = None,
    upstream_url: str | None = None,
    upstream_headers: dict[str, str] | None = None,
    match_mode: str = "sequence",
    ignore_fields: Collection[str] | None = None,
    faults: dict[int, dict[str, Any]] | None = None,
    protocol: str = "http",
    model: str = "replay-fixture",
    description: str = "",
    allow_errors: bool = False,
    host: str = "127.0.0.1",
) -> Iterator[ReplayServer]:
    """Run an in-process HTTP/SSE replay server and raise unhandled miss errors on exit."""
    server = ReplayServer(
        cassette_path,
        mode=mode,
        upstream_url=upstream_url,
        upstream_headers=upstream_headers,
        match_mode=match_mode,
        ignore_fields=ignore_fields,
        faults=faults,
        protocol=protocol,
        model=model,
        description=description,
        host=host,
    ).start()
    try:
        yield server
    finally:
        server.close()
    if not allow_errors and server.errors:
        raise server.errors[0]
