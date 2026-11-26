# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json
from types import SimpleNamespace

import pytest

from library.operators.diagnose.ahe_debugger import AHEDebugger
from library.orchestrators.ahe.config import normalize_ahe

pytestmark = pytest.mark.unit


def test_defaults_and_debugger_off_needs_no_model():
    config = normalize_ahe({})
    assert config == dict(
        max_steps=10,
        target_score=1.0,
        use_debugger=True,
        debugger_max_tasks=90,
        max_evidence_chars=30000,
    )
    config["use_debugger"] = False
    ctx = SimpleNamespace(
        config=dict(ahe=json.dumps(config), primary_metric="score"),
        inputs=dict(declined_edits=[], train_inputs={"a": {"prompt": "question"}}),
        record=lambda *_: None,
    )
    report = AHEDebugger().diagnose(
        SimpleNamespace(snapshot_id="parent"),
        dict(items=[dict(task_id="a", scores=dict(score=0))]),
        ctx,
    )
    assert json.loads(report.summary)["failures"] == ["a"]


def test_large_rollouts_keep_failure_details_and_debugger_overview(monkeypatch):
    config = normalize_ahe({"max_evidence_chars": 30000, "debugger_max_tasks": 2})
    calls = []
    records = {}

    def debug(ctx, key, instructions, payload):
        calls.append((key, json.loads(payload["evidence"])))
        return "Investigate core loop termination" if key == "ahe-overview" else "Task diagnosis"

    monkeypatch.setattr("library.operators.diagnose.ahe_debugger.invoke", debug)
    ctx = SimpleNamespace(
        config=dict(ahe=json.dumps(config), primary_metric="score"),
        inputs=dict(declined_edits=[], train_inputs={
            "a-success": {"prompt": "success " * 30000},
            "z-failure": {"prompt": "failure question"},
        }),
        record=lambda key, value: records.update({key: value}),
    )
    rollout = dict(items=[
        dict(task_id="a-success", scores=dict(score=1), trace="large trace " * 30000),
        dict(task_id="z-failure", scores=dict(score=0), answer="wrong answer"),
    ])
    report = AHEDebugger().diagnose(SimpleNamespace(snapshot_id="parent"), rollout, ctx)
    evidence = json.loads(report.summary)
    assert len(report.summary) <= 30000
    assert evidence["truncated"] is True
    assert evidence["agent_debugger_overview"] == "Investigate core loop termination"
    assert evidence["agent_debugger_reports"]["z-failure"] == "Task diagnosis"
    assert list(evidence["rollouts"])[0] == "z-failure"
    assert evidence["rollouts"]["z-failure"]["items"][0]["answer"] == "wrong answer"
    assert calls[0][1]["task_id"] == "z-failure"
    assert records["ahe-evidence"]["rollouts"]["a-success"]["items"][0]["trace"] == rollout["items"][0]["trace"]


@pytest.mark.parametrize("limit", [1, 2, 20, 100, 1000])
def test_evidence_budget_preserves_json_with_escaped_text(limit):
    from library.operators.diagnose.ahe_debugger import bounded_evidence

    text = bounded_evidence({"overview": '\\"\n中文' * 1000}, limit)
    json.loads(text)
    assert len(text) <= limit
