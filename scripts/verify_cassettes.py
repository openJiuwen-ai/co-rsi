#!/usr/bin/env python3
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Validate committed replay cassettes offline and probe live upstreams for protocol drift."""

from __future__ import annotations

import argparse
import copy
import http.client
import json
import logging
import os
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlsplit

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from tests.support.replay.cassette import (  # noqa: E402
    Cassette,
    Interaction,
    ProtocolError,
    scan_cassette_secrets,
    scrub_headers,
)
from tests.support.replay.server import _encode_response_record  # noqa: E402

VALID_PROTOCOLS = frozenset({"chat", "responses", "messages", "http"})
DEFAULT_CASSETTE_DIR = ROOT / "tests" / "cassettes"
OUT_LOG = logging.getLogger(__name__ + ".out")
ERR_LOG = logging.getLogger(__name__ + ".err")


def _configure_cli_loggers() -> None:
    """Bind CLI loggers to current stdout/stderr streams for clean test capture."""
    for logger, stream in ((OUT_LOG, sys.stdout), (ERR_LOG, sys.stderr)):
        logger.setLevel(logging.INFO)
        logger.propagate = False
        logger.handlers.clear()
        handler = logging.StreamHandler(stream)
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)


def _is_ci_environment() -> bool:
    return os.environ.get("CI", "").strip().lower() in {"1", "true", "yes"}


def _ensure_live_allowed() -> None:
    if _is_ci_environment() and os.environ.get("CORSI_ALLOW_LIVE_VERIFY", "").strip() != "1":
        raise RuntimeError("Live cassette verification is disabled in CI unless CORSI_ALLOW_LIVE_VERIFY=1")


def _collect_usage_keys(payload: Mapping[str, Any]) -> set[str]:
    keys: set[str] = set()
    usage = payload.get("usage")
    if isinstance(usage, Mapping):
        keys.update(str(k) for k in usage)
    for nested in ("response", "message"):
        child = payload.get(nested)
        if isinstance(child, Mapping) and isinstance(child.get("usage"), Mapping):
            keys.update(str(k) for k in child["usage"])
    return keys


def _parse_sse_signature(chunks: Sequence[str]) -> dict[str, Any]:
    raw_text = "".join(chunks).replace("\r\n", "\n")
    sse_events: set[str] = set()
    top_keys: set[str] = set()
    event_types: set[str] = set()
    usage_keys: set[str] = set()
    has_done = False

    for line in raw_text.splitlines():
        if line.startswith("event:"):
            sse_events.add(line.partition(":")[2].strip())
            continue
        if not line.startswith("data:"):
            continue
        payload = line.partition(":")[2].strip()
        if payload == "[DONE]":
            has_done = True
            continue
        try:
            parsed = json.loads(payload)
        except json.JSONDecodeError:
            continue
        if not isinstance(parsed, Mapping):
            continue
        top_keys.update(str(k) for k in parsed)
        if isinstance(parsed.get("type"), str):
            event_types.add(parsed["type"])
        usage_keys.update(_collect_usage_keys(parsed))

    return {
        "sse_events": sorted(sse_events),
        "top_keys": sorted(top_keys),
        "event_types": sorted(event_types),
        "usage_keys": sorted(usage_keys),
        "has_done": has_done,
    }


def extract_response_signature(protocol: str, response: Mapping[str, Any]) -> dict[str, Any]:
    """Extract structural protocol markers from a recorded or live HTTP response."""
    status = int(response.get("status", 0))
    status_class = f"{status // 100}xx" if status >= 100 else "0xx"
    if "sse_chunks" in response:
        parsed = _parse_sse_signature(response["sse_chunks"])
        return {
            "protocol": protocol,
            "status_class": status_class,
            "format": "sse",
            **parsed,
        }
    if "body_json" in response:
        body = response["body_json"]
        top_keys = sorted(str(k) for k in body) if isinstance(body, Mapping) else []
        usage_keys = sorted(_collect_usage_keys(body)) if isinstance(body, Mapping) else []
        return {
            "protocol": protocol,
            "status_class": status_class,
            "format": "json",
            "sse_events": [],
            "top_keys": top_keys,
            "event_types": [],
            "usage_keys": usage_keys,
            "has_done": False,
        }
    return {
        "protocol": protocol,
        "status_class": status_class,
        "format": "other",
        "sse_events": [],
        "top_keys": [],
        "event_types": [],
        "usage_keys": [],
        "has_done": False,
    }


def compare_protocol_signatures(golden: Mapping[str, Any], candidate: Mapping[str, Any]) -> dict[str, Any]:
    """Detect breaking structural protocol drift between a golden signature and a live response."""
    issues: list[str] = []
    if golden.get("status_class") != candidate.get("status_class"):
        issues.append(f"status_class changed: {golden.get('status_class')} -> {candidate.get('status_class')}")
    if golden.get("format") != candidate.get("format"):
        issues.append(f"format changed: {golden.get('format')} -> {candidate.get('format')}")

    for field_name, label in (
        ("top_keys", "top-level keys"),
        ("sse_events", "SSE events"),
        ("event_types", "SSE event types"),
        ("usage_keys", "usage keys"),
    ):
        missing = sorted(set(golden.get(field_name, ())) - set(candidate.get(field_name, ())))
        if missing:
            issues.append(f"missing {label}: {missing}")

    if golden.get("has_done") and not candidate.get("has_done"):
        issues.append("missing SSE [DONE] sentinel")

    return {"status": "ok" if not issues else "drift", "issues": issues}


def _check_protocol_completeness(protocol: str, signature: Mapping[str, Any]) -> list[str]:
    if signature.get("status_class") != "2xx":
        return []
    fmt = signature.get("format")
    top_keys = set(signature.get("top_keys", ()))
    sse_events = set(signature.get("sse_events", ()))
    event_types = set(signature.get("event_types", ()))
    usage_keys = set(signature.get("usage_keys", ()))
    has_usage = "usage" in top_keys or bool(usage_keys)
    issues: list[str] = []

    if protocol == "chat":
        if "choices" not in top_keys:
            issues.append("chat response missing 'choices'")
        if fmt == "sse" and not signature.get("has_done"):
            issues.append("chat SSE stream missing [DONE] sentinel")
        if not has_usage:
            issues.append("chat response missing usage metadata")
    elif protocol == "responses":
        if fmt == "json" and "output" not in top_keys:
            issues.append("responses JSON missing 'output'")
        if fmt == "sse" and "response.completed" not in event_types:
            issues.append("responses SSE stream missing 'response.completed'")
        if not has_usage:
            issues.append("responses payload missing usage metadata")
    elif protocol == "messages":
        if fmt == "json" and "content" not in top_keys:
            issues.append("messages JSON missing 'content'")
        if fmt == "sse":
            missing = sorted({"message_start", "message_delta", "message_stop"} - (sse_events | event_types))
            if missing:
                issues.append(f"messages SSE stream missing events: {missing}")
        if not has_usage:
            issues.append("messages payload missing usage metadata")
    return issues


def validate_cassette_file(
    path: Path,
    *,
    max_age_days: int = 90,
    now: datetime | None = None,
    fail_on_stale: bool = False,
) -> dict[str, Any]:
    """Run offline schema, secret-scan, protocol-shape, and freshness checks on one cassette."""
    issues: list[str] = []
    warnings: list[str] = []
    try:
        cassette = Cassette.load(path)
    except (ProtocolError, OSError) as exc:
        return {
            "path": str(path),
            "ok": False,
            "protocol": "",
            "interactions": 0,
            "age_days": None,
            "issues": [str(exc)],
            "warnings": [],
        }

    issues.extend(scan_cassette_secrets(path))
    if cassette.protocol not in VALID_PROTOCOLS:
        issues.append(f"unsupported protocol {cassette.protocol!r}; expected one of {sorted(VALID_PROTOCOLS)}")
    if not cassette.model.strip():
        issues.append("cassette metadata missing non-empty 'model'")
    if not cassette.interactions:
        issues.append("cassette contains zero interactions")

    age_days: float | None = None
    try:
        recorded_dt = datetime.fromisoformat(cassette.recorded_at)
        if recorded_dt.tzinfo is None:
            recorded_dt = recorded_dt.replace(tzinfo=UTC)
        ref_now = now or datetime.now(UTC)
        age_days = round((ref_now - recorded_dt).total_seconds() / 86400.0, 2)
        if max_age_days >= 0 and age_days > max_age_days:
            msg = f"cassette age {age_days}d exceeds max_age_days={max_age_days}d; re-record recommended"
            if fail_on_stale:
                issues.append(msg)
            else:
                warnings.append(msg)
    except ValueError:
        issues.append(f"invalid ISO-8601 recorded_at timestamp: {cassette.recorded_at!r}")

    for item in cassette.interactions:
        sig = extract_response_signature(cassette.protocol, item.response)
        for msg in _check_protocol_completeness(cassette.protocol, sig):
            issues.append(f"interaction[{item.index}]: {msg}")

    return {
        "path": str(path),
        "ok": not issues,
        "protocol": cassette.protocol,
        "interactions": len(cassette.interactions),
        "age_days": age_days,
        "issues": issues,
        "warnings": warnings,
    }


def _resolve_target_path(base_path: str, req_path: str, query: Mapping[str, Any]) -> str:
    base_clean = base_path.rstrip("/")
    target = req_path
    if base_clean and not target.startswith(base_clean + "/") and target != base_clean:
        target = f"{base_clean}{target}"
    if query:
        target = f"{target}?{urlencode(query, doseq=True)}"
    return target


def _auth_headers(protocol: str, api_key: str, recorded_headers: Mapping[str, Any]) -> dict[str, str]:
    skip_headers = {"host", "content-length", "accept-encoding", "connection", "authorization", "x-api-key"}
    headers = {
        str(k): str(v)
        for k, v in recorded_headers.items()
        if str(k).lower() not in skip_headers
    }
    if protocol == "messages":
        headers["x-api-key"] = api_key
        headers.setdefault("anthropic-version", "2023-06-01")
    elif api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    headers.setdefault("Content-Type", "application/json")
    return headers


def _send_upstream_request(
    upstream_url: str,
    request_record: Mapping[str, Any],
    *,
    protocol: str,
    api_key: str,
    model: str | None = None,
    timeout: int = 60,
) -> tuple[dict[str, Any], dict[str, Any]]:
    base = urlsplit(upstream_url)
    conn_cls = http.client.HTTPSConnection if base.scheme == "https" else http.client.HTTPConnection
    body = copy.deepcopy(request_record.get("body"))
    if model and isinstance(body, dict) and "model" in body:
        body["model"] = model
    if body is None:
        raw_body = b""
    elif isinstance(body, (dict, list)):
        raw_body = json.dumps(body, ensure_ascii=False).encode("utf-8")
    else:
        raw_body = str(body).encode("utf-8")

    headers = _auth_headers(protocol, api_key, request_record.get("headers", {}))
    if raw_body:
        headers["Content-Length"] = str(len(raw_body))

    target_path = _resolve_target_path(base.path, str(request_record["path"]), request_record.get("query", {}))
    conn = conn_cls(base.hostname, base.port, timeout=timeout)
    try:
        conn.request(str(request_record["method"]), target_path, raw_body or None, headers)
        resp = conn.getresponse()
        resp_headers = scrub_headers(dict(resp.getheaders()))
        raw_resp = resp.read()
        status = resp.status
    finally:
        conn.close()

    sent_req = {
        "method": request_record["method"],
        "path": request_record["path"],
        "query": dict(request_record.get("query", {})),
        "headers": scrub_headers(headers),
        "body": body,
    }
    return sent_req, _encode_response_record(status, resp_headers, raw_resp)


def probe_live_cassette(
    cassette_path: Path,
    *,
    upstream_url: str,
    api_key: str = "",
    model: str | None = None,
    timeout: int = 60,
) -> dict[str, Any]:
    """Replay the opening interaction against a live endpoint and report protocol drift."""
    _ensure_live_allowed()
    cassette = Cassette.load(cassette_path)
    if not cassette.interactions:
        raise ProtocolError(f"Cassette contains no interactions: {cassette_path}")

    first = cassette.interactions[0]
    _, live_resp = _send_upstream_request(
        upstream_url,
        first.request,
        protocol=cassette.protocol,
        api_key=api_key,
        model=model,
        timeout=timeout,
    )
    golden_sig = extract_response_signature(cassette.protocol, first.response)
    live_sig = extract_response_signature(cassette.protocol, live_resp)
    comparison = compare_protocol_signatures(golden_sig, live_sig)
    return {
        "cassette": str(cassette_path),
        "protocol": cassette.protocol,
        "status": comparison["status"],
        "issues": comparison["issues"],
        "golden_signature": golden_sig,
        "live_signature": live_sig,
    }


def rerecord_cassette(
    cassette_path: Path,
    *,
    upstream_url: str,
    api_key: str = "",
    model: str | None = None,
    timeout: int = 60,
) -> Cassette:
    """Re-record every interaction in an existing cassette against a live endpoint and save scrubbed JSONL."""
    _ensure_live_allowed()
    cassette = Cassette.load(cassette_path)
    refreshed: list[Interaction] = []
    for idx, item in enumerate(cassette.interactions):
        sent_req, live_resp = _send_upstream_request(
            upstream_url,
            item.request,
            protocol=cassette.protocol,
            api_key=api_key,
            model=model,
            timeout=timeout,
        )
        refreshed.append(Interaction(index=idx, request=sent_req, response=live_resp))

    updated = Cassette(
        protocol=cassette.protocol,
        model=model or cassette.model,
        description=cassette.description,
        recorded_at=datetime.now(UTC).isoformat(),
        version=cassette.version,
        interactions=refreshed,
    )
    updated.save(cassette_path)
    return updated


def _discover_cassettes(paths: Sequence[str]) -> list[Path]:
    if not paths:
        return sorted(DEFAULT_CASSETTE_DIR.rglob("*.jsonl")) if DEFAULT_CASSETTE_DIR.is_dir() else []
    discovered: list[Path] = []
    for item in paths:
        target = Path(item)
        if target.is_dir():
            discovered.extend(sorted(target.rglob("*.jsonl")))
        else:
            discovered.append(target)
    return discovered


def _resolve_live_options(
    cassette_path: Path,
    *,
    upstream_url: str | None,
    api_key_env: str | None,
) -> tuple[str, str]:
    cassette = Cassette.load(cassette_path)
    resolved_url = upstream_url or os.environ.get("CORSI_DRIFT_BASE_URL", "")
    if not resolved_url:
        env_name = "ANTHROPIC_BASE_URL" if cassette.protocol == "messages" else "OPENAI_BASE_URL"
        resolved_url = os.environ.get(env_name, "")
    if not resolved_url:
        raise ValueError("Live verification requires --upstream-url or CORSI_DRIFT_BASE_URL / provider base URL")
    key_env = api_key_env or ("ANTHROPIC_API_KEY" if cassette.protocol == "messages" else "OPENAI_API_KEY")
    return resolved_url, os.environ.get(key_env, "")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", help="Cassette files or directories (defaults to tests/cassettes/)")
    parser.add_argument("--check", action="store_true", help="Run offline schema, secret, and freshness checks")
    parser.add_argument(
        "--max-age-days",
        type=int,
        default=90,
        help="Warn when cassettes are older than N days (default: 90)",
    )
    parser.add_argument(
        "--fail-on-stale",
        action="store_true",
        help="Fail (exit 1) when cassettes exceed --max-age-days instead of emitting a warning",
    )
    parser.add_argument("--live-probe", type=Path, help="Probe one cassette against a live endpoint for drift")
    parser.add_argument("--rerecord", type=Path, help="Re-record all interactions of one cassette from upstream")
    parser.add_argument("--upstream-url", help="Base URL for --live-probe or --rerecord")
    parser.add_argument("--api-key-env", help="Env var holding the upstream API key")
    parser.add_argument("--model", help="Optional model name override for live requests")
    parser.add_argument("--timeout", type=int, default=60, help="HTTP timeout seconds for live verification")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point for offline cassette hygiene checks and live protocol drift probing."""
    _configure_cli_loggers()
    args = _build_parser().parse_args(argv)
    if args.live_probe and args.rerecord:
        ERR_LOG.error("Error: --live-probe and --rerecord are mutually exclusive")
        return 1

    if args.live_probe or args.rerecord:
        target = args.live_probe or args.rerecord
        try:
            url, api_key = _resolve_live_options(
                target,
                upstream_url=args.upstream_url,
                api_key_env=args.api_key_env,
            )
            if args.live_probe:
                report = probe_live_cassette(
                    target,
                    upstream_url=url,
                    api_key=api_key,
                    model=args.model,
                    timeout=args.timeout,
                )
                summary = f"{report['status']}: {target}"
                OUT_LOG.info("%s", json.dumps(report, ensure_ascii=False, indent=2) if args.json else summary)
                if not args.json and report["issues"]:
                    for issue in report["issues"]:
                        OUT_LOG.info("  - %s", issue)
                return 0 if report["status"] == "ok" else 1
            refreshed = rerecord_cassette(
                target,
                upstream_url=url,
                api_key=api_key,
                model=args.model,
                timeout=args.timeout,
            )
            payload = {"status": "rerecorded", "cassette": str(target), "interactions": len(refreshed.interactions)}
            text = f"Re-recorded {target} ({len(refreshed.interactions)} interactions)"
            OUT_LOG.info("%s", json.dumps(payload, ensure_ascii=False) if args.json else text)
            return 0
        except (ProtocolError, OSError, ValueError, RuntimeError) as exc:
            ERR_LOG.error("Error: %s", exc)
            return 1

    cassettes = _discover_cassettes(args.paths)
    if not cassettes:
        ERR_LOG.error("No cassette files found")
        return 1
    results = [
        validate_cassette_file(path, max_age_days=args.max_age_days, fail_on_stale=args.fail_on_stale)
        for path in cassettes
    ]
    failed = [item for item in results if not item["ok"]]
    warning_count = sum(len(item["warnings"]) for item in results)
    if args.json:
        payload = {"ok": not failed, "warnings": warning_count, "results": results}
        OUT_LOG.info("%s", json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for item in results:
            label = "FAIL" if not item["ok"] else ("WARN" if item["warnings"] else "OK")
            OUT_LOG.info("[%s] %s (%s, %s interactions)", label, item["path"], item["protocol"], item["interactions"])
            for issue in item["issues"]:
                OUT_LOG.info("  - %s", issue)
            for warning in item["warnings"]:
                OUT_LOG.warning("  ! %s", warning)
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
