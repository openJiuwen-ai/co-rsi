# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import sqlite3
import uuid

from corsi.adapters.workers.agentic.native_usage import session_usage


def test_agentic_session_counts_usage_from_request_ledger(tmp_path):
    sid = str(uuid.uuid4())
    directory = tmp_path / ".jiuwenswarm/agent/sessions" / sid
    directory.mkdir(parents=True)
    path = directory / "session_token_usage.sqlite3"
    with sqlite3.connect(path) as db:
        db.execute(
            "CREATE TABLE usage_events(request_id TEXT PRIMARY KEY, category TEXT, "
            "input_tokens INTEGER, output_tokens INTEGER)"
        )
        db.executemany(
            "INSERT INTO usage_events VALUES(?,?,?,?)",
            [("r1", "main", 100, 20), ("r2", "main", 200, 30), ("r3", "summary", None, 10)],
        )
    value = session_usage(sid, tmp_path, "call-A")
    assert value["input_tokens"] == 300 and value["output_tokens"] == 50
    assert value["calls"] == 2 and value["total_tokens"] == 350
    assert not value["complete"] and value["missing_usage_calls"] == 1
    assert session_usage(str(uuid.uuid4()), tmp_path, "call-B")["complete"] is False
