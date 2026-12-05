# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""The CANNBench public projection discards private run evidence."""

import json

from tests.support.paths import PROJECT

TOOLS = PROJECT / "plugins/rsi-lab/tools"


def test_projection_stays_public(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(TOOLS))
    import rsi_lab_cannbench_runtime as runtime

    (tmp_path / "archive.jsonl").touch()
    raw = dict(
        run_id="cann-run",
        config_recorded=True,
        calls=[dict(stage="diagnose", status="running", result="private-access-token")],
        evaluations=[
            dict(snapshot_id="b" * 64, split="val", complete=True, metrics=dict(score=2, private=100))
        ],
        result=dict(selected_version="b" * 64, reason="attempt_limit", private="hidden"),
    )
    monkeypatch.setattr(runtime.records, "summary", lambda _: raw)
    state = runtime.projection(tmp_path, True)
    assert (
        state["calls"][0]["stage"] == "diagnose" and state["result"]["selected_version"] == "b" * 64
    )
    assert state["evaluations"][0]["snapshot_id"] == "b" * 64
    assert state["evaluations"][0]["metrics"] == {"score": 2}
    assert "private" not in json.dumps(state)
