# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Component response envelopes retain schema, privacy and atomic edit checks."""

import json
from types import SimpleNamespace

import pytest

from corsi.contracts.models import DiagnosisReport, DiagnosticFinding
from corsi.contracts.validation import InvalidOperatorOutput
from library.common.operators.diagnose.component_rca import ComponentDiagnose
from library.common.operators.optimize.component_rca import ComponentOptimize
from tests.unit_tests.library.common.operators.component_workspace import config, workspace
from tests.unit_tests.library.common.operators.resource_responses import Model, context


def finding(component="code", path="runtime/agent.py"):
    return DiagnosticFinding(
        "Train failure observed",
        "Reusable implementation correction",
        ("train-1",),
        (path,),
        (component,),
        "",
    )


@pytest.mark.parametrize("envelope", ["plain", "json_fence", "bare_fence"])
def test_native_diagnosis_uses_mapping_keys_and_complete_json_envelopes(tmp_path, envelope):
    store, root, scope = workspace(tmp_path)
    body = json.dumps(
        dict(
            summary="Train observation",
            findings=[
                dict(
                    observation="Wrong Train answer",
                    hypothesis="Improve reusable reasoning",
                    task_ids=["train-1"],
                    paths=["runtime/agent.py"],
                    components=["code"],
                    insufficient_evidence="",
                )
            ],
        )
    )
    reply = (
        body
        if envelope == "plain"
        else ("```json\n" if envelope == "json_fence" else "```\n") + body + "\n```"
    )
    model, recorded = Model([reply]), {}
    rollout = dict(
        split="train",
        snapshot_id=root.snapshot_id,
        items=[dict(task_id="train-1", status="graded", scores=dict(correct=0), calls=[])],
    )
    diagnosis = ComponentDiagnose(**config()).diagnose(
        store.view(root, scope), rollout, context(model, recorded)
    )
    assert diagnosis.findings[0].components == ("code",)
    sent = model.requests[0]["messages"][0]["content"]
    assert 'exact component name from: ["code", "config", "tool"]' in sent
    assert "not file paths" in sent
    assert len(model.requests) == 1
    assert ("diagnosis-envelope" in recorded) == (envelope != "plain")
    assert recorded["diagnosis-input"]["messages"][0]["content"] in sent


@pytest.mark.parametrize(
    "bad", ["path_component", "unknown_component", "private_task", "prose", "duplicate_key"]
)
def test_native_diagnosis_envelope_does_not_repair_invalid_references_or_json(tmp_path, bad):
    store, root, scope = workspace(tmp_path)
    item = dict(
        observation="Train observation",
        hypothesis="Reusable correction",
        task_ids=["train-1"],
        paths=["runtime/agent.py"],
        components=["code"],
        insufficient_evidence="",
    )
    if bad == "path_component":
        item["components"] = ["runtime/agent.py"]
    if bad == "unknown_component":
        item["components"] = ["invented"]
    if bad == "private_task":
        item["task_ids"] = ["private-test"]
    body = json.dumps(dict(summary="Train observation", findings=[item]))
    if bad == "prose":
        body = "Here is the answer:\n" + body
    if bad == "duplicate_key":
        body = body.replace('"summary":', '"summary":"duplicate","summary":', 1)
    reply = "```json\n" + body + "\n```"
    model = Model([reply])
    rollout = dict(
        split="train",
        snapshot_id=root.snapshot_id,
        items=[dict(task_id="train-1", status="graded", scores=dict(correct=0), calls=[])],
    )
    with pytest.raises(ValueError):
        ComponentDiagnose(**config()).diagnose(store.view(root, scope), rollout, context(model, {}))
    assert len(model.requests) == 1


@pytest.mark.parametrize(
    ("kind", "error_type", "reason"),
    [
        pytest.param("legal", None, None, id="legal"),
        pytest.param(
            "readonly",
            InvalidOperatorOutput,
            "exceeds selected editable component paths",
            id="readonly",
        ),
        pytest.param("budget", ValueError, "exceeds edit budget", id="budget"),
        pytest.param(
            "config", ValueError, r"agent\.yaml permits resource selections only", id="config"
        ),
    ],
)
@pytest.mark.parametrize("envelope", ["plain", "json_fence", "bare_fence"])
def test_a_targeted_patch_is_bounded_and_atomic(tmp_path, kind, error_type, reason, envelope):
    store, root, scope = workspace(tmp_path)
    operations = [dict(op="write", path="runtime/agent.py", content="answer = 'new'\n")]
    findings = [finding()]
    if kind == "readonly":
        operations.append(dict(op="write", path="prompts/system.md", content="not permitted"))
    elif kind == "budget":
        operations.append(dict(op="write", path="runtime/agent.py", content="again"))
    elif kind == "config":
        findings.append(finding("config", "agent.yaml"))
        operations.append(dict(op="write", path="agent.yaml", content="max_turns: 999\n"))
    reply = json.dumps(dict(operations=operations))
    if envelope != "plain":
        reply = ("```json\n" if envelope == "json_fence" else "```\n") + reply + "\n```"
    model, recorded = Model([reply]), {}
    ctx = context(model, recorded)
    ctx.history = (SimpleNamespace(reason="GATE_PRIVATE_FEEDBACK"),)
    with store.edit(root, scope) as candidate:
        operator = ComponentOptimize(**config(edit_budget=1 if kind == "budget" else 4))
        diagnosis = DiagnosisReport(root.snapshot_id, "Train diagnosis", tuple(findings))
        if kind == "legal":
            operator.optimize(candidate, diagnosis, ctx)
            assert candidate.read_bytes("runtime/agent.py") == b"answer = 'new'\n"
            data = json.loads(model.requests[0]["messages"][1]["content"])
            assert data["targets"] == ["runtime/agent.py"] and data["history"] == []
        else:
            with pytest.raises(error_type, match=reason):
                operator.optimize(candidate, diagnosis, ctx)
            assert candidate.read_bytes("runtime/agent.py") == b"answer = 'old'\n"
        assert "GATE_PRIVATE_FEEDBACK" not in json.dumps(model.requests)
        assert len(model.requests) == 1


@pytest.mark.parametrize(
    ("bad", "error_type", "reason"),
    [
        pytest.param("prose", json.JSONDecodeError, "Expecting value", id="prose"),
        pytest.param("trailing", InvalidOperatorOutput, "Invalid operations JSON", id="trailing"),
        pytest.param("duplicate_key", ValueError, "Duplicate JSON key", id="duplicate_key"),
        pytest.param("broken", json.JSONDecodeError, "Expecting value", id="broken"),
        pytest.param(
            "wrong_schema",
            InvalidOperatorOutput,
            "containing only an operations list",
            id="wrong_schema",
        ),
    ],
)
def test_patch_envelope_does_not_repair_invalid_output(tmp_path, bad, error_type, reason):
    store, root, scope = workspace(tmp_path)
    body = json.dumps(
        dict(operations=[dict(op="write", path="runtime/agent.py", content="changed")])
    )
    if bad == "prose":
        body = "Here is a patch:\n" + body
    if bad == "duplicate_key":
        body = '{"operations":[],"operations":[]}'
    if bad == "broken":
        body = '{"operations":['
    if bad == "wrong_schema":
        body = '{"edits":[]}'
    reply = "```json\n" + body + "\n```"
    if bad == "trailing":
        reply += "\nextra prose"
    model = Model([reply])
    with store.edit(root, scope) as candidate:
        with pytest.raises(error_type, match=reason):
            ComponentOptimize(**config()).optimize(
                candidate,
                DiagnosisReport(root.snapshot_id, "Train", (finding(),)),
                context(model, {}),
            )
        assert candidate.read_bytes("runtime/agent.py") == b"answer = 'old'\n"
    assert len(model.requests) == 1
