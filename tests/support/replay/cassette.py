# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Cassette schema, serialization, request matching, and secret scrubbing."""

from __future__ import annotations

import base64
import hashlib
import json
import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SENSITIVE_HEADERS = frozenset(
    {
        "authorization",
        "x-api-key",
        "api-key",
        "proxy-authorization",
        "cookie",
        "set-cookie",
    }
)
VOLATILE_HEADERS = frozenset(
    {
        "host",
        "date",
        "user-agent",
        "content-length",
        "accept-encoding",
        "connection",
        "x-request-id",
        "x-trace-id",
        "traceparent",
    }
)
DEFAULT_IGNORE_FIELDS = frozenset({"request_id", "timestamp", "user", "metadata"})

SECRET_PATTERNS = (
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._-]{16,}"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"),
)


class ProtocolError(RuntimeError):
    """Raised when a cassette file or recorded HTTP payload is malformed."""


class CassetteMissError(AssertionError):
    """Raised when an incoming replay request does not match the cassette."""


def scrub_text(text: str) -> str:
    """Replace embedded token or key patterns with a static placeholder."""
    scrubbed = text
    for pattern in SECRET_PATTERNS:
        scrubbed = pattern.sub("<REDACTED>", scrubbed)
    return scrubbed


def scrub_value(value: Any) -> Any:
    """Recursively scrub secret patterns from JSON-compatible values."""
    if isinstance(value, str):
        return scrub_text(value)
    if isinstance(value, list):
        return [scrub_value(item) for item in value]
    if isinstance(value, dict):
        return {key: scrub_value(item) for key, item in value.items()}
    return value


def scrub_headers(headers: Mapping[str, str]) -> dict[str, str]:
    """Normalize HTTP headers, dropping volatile fields and redacting credentials."""
    cleaned: dict[str, str] = {}
    for key, value in headers.items():
        lowered = key.lower()
        if lowered in VOLATILE_HEADERS:
            continue
        cleaned[lowered] = "<REDACTED>" if lowered in SENSITIVE_HEADERS else scrub_text(str(value))
    return cleaned


def _strip_ignored(value: Any, ignore_fields: frozenset[str]) -> Any:
    if isinstance(value, list):
        return [_strip_ignored(item, ignore_fields) for item in value]
    if isinstance(value, dict):
        return {
            key: _strip_ignored(item, ignore_fields)
            for key, item in sorted(value.items())
            if key not in ignore_fields
        }
    return value


def normalize_body_key(body: Any, ignore_fields: Collection[str] = DEFAULT_IGNORE_FIELDS) -> str:
    """Compute a stable SHA-256 matching key after stripping volatile JSON fields."""
    normalized = _strip_ignored(body, frozenset(ignore_fields))
    encoded = json.dumps(normalized, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def split_sse_frames(raw: bytes) -> list[str]:
    """Split a UTF-8 SSE byte stream into individual frames preserving trailing blank lines."""
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if not text:
        return []
    parts = text.split("\n\n")
    frames = [f"{part}\n\n" for part in parts[:-1] if part]
    if parts[-1]:
        frames.append(parts[-1])
    return frames


def scan_cassette_secrets(path: Path) -> list[str]:
    """Inspect a cassette file and report any unredacted credentials or secret patterns."""
    issues: list[str] = []
    content = path.read_text(encoding="utf-8")
    for line_no, line in enumerate(content.splitlines(), start=1):
        for pattern in SECRET_PATTERNS:
            if pattern.search(line):
                issues.append(f"{path}:{line_no}: matched secret pattern {pattern.pattern}")
        if not line.strip():
            continue
        entry = json.loads(line)
        if entry.get("type") != "interaction":
            continue
        for side in ("request", "response"):
            headers = entry.get(side, {}).get("headers", {})
            for key, value in headers.items():
                if key.lower() in SENSITIVE_HEADERS and value != "<REDACTED>":
                    issues.append(f"{path}:{line_no}: unredacted {side} header {key!r}")
    return issues


@dataclass
class Interaction:
    """One recorded HTTP request/response exchange."""

    index: int
    request: dict[str, Any]
    response: dict[str, Any]

    def scrubbed(self) -> Interaction:
        """Return a deep-scrubbed copy ready for disk persistence."""
        req = {
            "method": self.request["method"],
            "path": self.request["path"],
            "query": scrub_value(dict(self.request.get("query", {}))),
            "headers": scrub_headers(self.request.get("headers", {})),
            "body": scrub_value(self.request.get("body")),
        }
        resp_in = self.response
        resp: dict[str, Any] = {
            "status": int(resp_in["status"]),
            "headers": scrub_headers(resp_in.get("headers", {})),
        }
        for field_name in ("sse_chunks", "body_json", "body_text", "body_b64"):
            if field_name in resp_in:
                val = resp_in[field_name]
                resp[field_name] = val if field_name == "body_b64" else scrub_value(val)
        return Interaction(index=self.index, request=req, response=resp)

    def response_bytes(self) -> bytes:
        """Encode the recorded non-streaming or streaming response body back to bytes."""
        if "sse_chunks" in self.response:
            return "".join(self.response["sse_chunks"]).encode("utf-8")
        if "body_json" in self.response:
            return json.dumps(self.response["body_json"], ensure_ascii=False).encode("utf-8")
        if "body_text" in self.response:
            return self.response["body_text"].encode("utf-8")
        if "body_b64" in self.response:
            return base64.b64decode(self.response["body_b64"])
        return b""


@dataclass
class Cassette:
    """Ordered sequence of scrubbed HTTP interactions and cassette metadata."""

    protocol: str = "http"
    model: str = "replay-fixture"
    description: str = ""
    recorded_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    version: int = 1
    interactions: list[Interaction] = field(default_factory=list)

    @classmethod
    def load(cls, path: Path) -> Cassette:
        """Load and validate a JSONL cassette from disk."""
        if not path.is_file():
            raise ProtocolError(f"Cassette file not found: {path}")
        lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if not lines:
            raise ProtocolError(f"Cassette file is empty: {path}")
        try:
            meta = json.loads(lines[0])
        except json.JSONDecodeError as exc:
            raise ProtocolError(f"Invalid cassette metadata JSON in {path}: {exc}") from exc
        if meta.get("type") != "meta" or meta.get("version") != 1:
            raise ProtocolError(f"Unsupported cassette metadata header in {path}: {meta!r}")

        interactions: list[Interaction] = []
        for idx, line in enumerate(lines[1:], start=2):
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ProtocolError(f"Invalid JSONL at {path}:{idx}: {exc}") from exc
            missing_req = row.get("type") != "interaction" or "request" not in row or "response" not in row
            if missing_req:
                raise ProtocolError(f"Invalid interaction entry at {path}:{idx}")
            interactions.append(
                Interaction(
                    index=int(row.get("index", len(interactions))),
                    request=row["request"],
                    response=row["response"],
                )
            )
        return cls(
            protocol=str(meta.get("protocol", "http")),
            model=str(meta.get("model", "replay-fixture")),
            description=str(meta.get("description", "")),
            recorded_at=str(meta.get("recorded_at", "")),
            version=1,
            interactions=interactions,
        )

    def save(self, path: Path) -> None:
        """Scrub all recorded exchanges and write them as UTF-8 JSONL."""
        path.parent.mkdir(parents=True, exist_ok=True)
        meta = {
            "type": "meta",
            "version": self.version,
            "protocol": self.protocol,
            "recorded_at": self.recorded_at,
            "model": self.model,
            "description": self.description,
        }
        rows = [json.dumps(meta, ensure_ascii=False)]
        for idx, item in enumerate(self.interactions):
            clean = item.scrubbed()
            entry = {
                "type": "interaction",
                "index": idx,
                "request": clean.request,
                "response": clean.response,
            }
            rows.append(json.dumps(entry, ensure_ascii=False))
        path.write_text("\n".join(rows) + "\n", encoding="utf-8")
