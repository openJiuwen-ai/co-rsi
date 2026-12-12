# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Unit tests for offline cassette hygiene checks and live protocol drift detection."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import scripts.verify_cassettes as verifier
from tests.support.replay import Cassette, Interaction, replay_server

CASSETTE_DIR = Path(__file__).resolve().parents[3] / "tests" / "cassettes"


def _write_chat_cassette(
    path: Path,
    *,
    recorded_at: str | None = None,
    with_usage: bool = True,
    raw_secret: bool = False,
) -> Path:
    usage = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
    chunk1 = 'data: {"id":"c1","choices":[{"index":0,"delta":{"role":"assistant","content":"ok"}}]}\n\n'
    chunk2_body: dict = {"id": "c1", "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
    if with_usage:
        chunk2_body["usage"] = usage
    chunk2 = f"data: {json.dumps(chunk2_body)}\n\n"
    interaction = Interaction(
        index=0,
        request={
            "method": "POST",
            "path": "/v1/chat/completions",
            "query": {},
            "headers": {"content-type": "application/json", "authorization": "<REDACTED>"},
            "body": {"model": "test-model", "stream": True, "messages": [{"role": "user", "content": "hi"}]},
        },
        response={
            "status": 200,
            "headers": {"content-type": "text/event-stream"},
            "sse_chunks": [chunk1, chunk2, "data: [DONE]\n\n"],
        },
    )
    cassette = Cassette(
        protocol="chat",
        model="test-model",
        description="fixture",
        recorded_at=recorded_at or datetime.now(UTC).isoformat(),
        interactions=[interaction],
    )
    cassette.save(path)
    if raw_secret:
        text = path.read_text(encoding="utf-8").replace("<REDACTED>", "sk-unredactedSecretKey1234567890")
        path.write_text(text, encoding="utf-8")
    return path


def test_committed_cassettes_pass_hygiene_cli(capsys):
    assert verifier.main(["--check", str(CASSETTE_DIR)]) == 0
    captured = capsys.readouterr()
    assert "[OK]" in captured.out
    assert captured.err == ""

    assert verifier.main(["--check", "--json", str(CASSETTE_DIR)]) == 0
    json_captured = capsys.readouterr()
    assert json.loads(json_captured.out)["ok"] is True
    assert json_captured.err == ""

    assert verifier.main(["--live-probe", "a", "--rerecord", "b"]) == 1
    err_captured = capsys.readouterr()
    assert err_captured.out == ""
    assert "mutually exclusive" in err_captured.err


def test_validate_catches_secrets_missing_fields_and_staleness(tmp_path):
    secret_file = _write_chat_cassette(tmp_path / "secret.jsonl", raw_secret=True)
    secret_report = verifier.validate_cassette_file(secret_file)
    assert not secret_report["ok"]
    assert any("secret" in issue or "unredacted" in issue for issue in secret_report["issues"])

    incomplete_file = _write_chat_cassette(tmp_path / "no_usage.jsonl", with_usage=False)
    incomplete_report = verifier.validate_cassette_file(incomplete_file)
    assert not incomplete_report["ok"]
    assert any("usage" in issue for issue in incomplete_report["issues"])

    stale_ts = (datetime.now(UTC) - timedelta(days=120)).isoformat()
    stale_file = _write_chat_cassette(tmp_path / "stale.jsonl", recorded_at=stale_ts)
    stale_report = verifier.validate_cassette_file(stale_file, max_age_days=90)
    assert stale_report["ok"]
    assert any("exceeds max_age_days=90" in w for w in stale_report["warnings"])
    assert verifier.main(["--check", str(stale_file)]) == 0
    strict_report = verifier.validate_cassette_file(stale_file, max_age_days=90, fail_on_stale=True)
    assert not strict_report["ok"]
    assert verifier.main(["--check", "--fail-on-stale", str(stale_file)]) == 1


def _sse_frame(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload)}\n\n"


def test_compare_protocol_signatures_flags_breaking_drift_and_ignores_benign_changes():
    golden = verifier.extract_response_signature(
        "messages",
        {
            "status": 200,
            "sse_chunks": [
                _sse_frame(
                    "message_start",
                    {"type": "message_start", "message": {"id": "m1", "usage": {"input_tokens": 5}}},
                ),
                _sse_frame(
                    "message_delta",
                    {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 3}},
                ),
                _sse_frame("message_stop", {"type": "message_stop"}),
            ],
        },
    )
    benign = verifier.extract_response_signature(
        "messages",
        {
            "status": 200,
            "sse_chunks": [
                _sse_frame(
                    "message_start",
                    {
                        "type": "message_start",
                        "message": {"id": "m2", "usage": {"input_tokens": 9}},
                        "extra_field": True,
                    },
                ),
                _sse_frame(
                    "message_delta",
                    {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 7}},
                ),
                _sse_frame("message_stop", {"type": "message_stop"}),
            ],
        },
    )
    assert verifier.compare_protocol_signatures(golden, benign)["status"] == "ok"

    drifted = verifier.extract_response_signature(
        "messages",
        {
            "status": 200,
            "sse_chunks": [
                _sse_frame(
                    "message_start",
                    {"type": "message_start", "message": {"id": "m3", "usage": {"input_tokens": 5}}},
                ),
                _sse_frame("message_stop", {"type": "message_stop"}),
            ],
        },
    )
    drift_report = verifier.compare_protocol_signatures(golden, drifted)
    assert drift_report["status"] == "drift"
    assert any("message_delta" in issue for issue in drift_report["issues"])
    assert any("output_tokens" in issue for issue in drift_report["issues"])


def test_live_probe_blocks_in_ci_unless_opted_in(tmp_path, monkeypatch):
    cassette = _write_chat_cassette(tmp_path / "ci.jsonl")
    monkeypatch.setenv("CI", "true")
    monkeypatch.delenv("CORSI_ALLOW_LIVE_VERIFY", raising=False)
    rc = verifier.main(["--live-probe", str(cassette), "--upstream-url", "http://127.0.0.1:1/v1"])
    assert rc == 1


def test_live_probe_e2e_against_local_replay_server(tmp_path, monkeypatch):
    monkeypatch.delenv("CI", raising=False)
    golden_path = _write_chat_cassette(tmp_path / "golden.jsonl", with_usage=True)
    drifted_path = _write_chat_cassette(tmp_path / "drifted.jsonl", with_usage=False)

    with replay_server(golden_path) as server:
        assert verifier.main(["--live-probe", str(golden_path), "--upstream-url", server.base_url]) == 0

    with replay_server(drifted_path) as drifted_server:
        assert verifier.main(["--live-probe", str(golden_path), "--upstream-url", drifted_server.base_url]) == 1
