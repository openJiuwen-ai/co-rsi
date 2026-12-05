# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""RRSI decisions use measured costs, accepted trajectories and explicit units."""

import json

import pytest

from corsi.contracts.interfaces import FilterContext, OptimizeContext
from corsi.contracts.models import DiagnosisReport, DiagnosticFinding, FileChange, ScopeView
from library.algorithms.rrsi.operators._rrsi import validate_edits
from library.algorithms.rrsi.operators.filter.rrsi_critic import RRSICritic
from library.algorithms.rrsi.operators.optimize.rrsi_patch import RRSIPatch
from tests.unit_tests.library.algorithms.rrsi.policy_cases import Model, Workspace


def test_patch_and_critic_bind_manifest_to_actual_candidate():
    workspace = Workspace()
    parent = ScopeView("parent", workspace.files)
    feedback = dict(edit_budget=1, components={"prompt": ["prompts/**"]}, untried=["prompt"])
    edit = dict(
        component="prompt",
        hypothesis="general verification procedure",
        operation=dict(
            op="replace",
            path="prompts/system.md",
            old_text="general instruction",
            new_text="improved instruction",
        ),
    )
    artifacts = {}
    ctx = OptimizeContext(
        call_id="attempt",
        config={"rrsi_feedback": json.dumps(feedback)},
        model=Model(json.dumps(dict(edits=[edit]))),
        record=artifacts.__setitem__,
    )
    RRSIPatch("improve reliability").optimize(
        workspace, DiagnosisReport("parent", "train only"), ctx
    )
    assert workspace.files["prompts/system.md"] == b"improved instruction"
    candidate = ScopeView("child", workspace.files)
    mutation_metadata = artifacts.get("mutation-metadata")
    assert isinstance(mutation_metadata, dict), "Missing mutation-metadata record"
    options = dict(
        rrsi_feedback=json.dumps(feedback),
        mutation_metadata=json.dumps(mutation_metadata),
    )
    verdict = json.dumps(dict(accept=True, reason="one general mechanism", components=["prompt"]))
    guard = FilterContext(
        call_id="attempt", config=options, model=Model(verdict), record=artifacts.__setitem__
    )
    diff = (FileChange("prompts/system.md", "modified"),)
    assert RRSICritic().check(parent, candidate, diff, {}, guard).accepted
    filter_metadata = artifacts.get("filter-metadata")
    assert isinstance(filter_metadata, dict), "Missing filter-metadata record"
    assert filter_metadata.get("candidate_id") == "child"
    hidden = ScopeView("other", {"prompts/system.md": b"undeclared instruction"})
    with pytest.raises(ValueError, match="differs"):
        RRSICritic().check(parent, hidden, diff, {}, guard)
    for invalid in ("partial JSON", RuntimeError("provider disconnected")):
        guard = FilterContext(
            call_id="attempt", config=options, model=Model(invalid), record=artifacts.__setitem__
        )
        with pytest.raises((ValueError, RuntimeError)):
            RRSICritic().check(parent, candidate, diff, {}, guard)


def test_complete_review_limit_and_reserved_slots_are_enforced_before_calls():
    feedback = dict(
        edit_budget=1,
        components={"prompt": ["prompts/**"]},
        untried=["prompt"],
        reserved_exploration=True,
    )
    with pytest.raises(ValueError, match="Reserved"):
        validate_edits([], feedback)
    calls = []

    class CountingModel:
        async def invoke(self, **kwargs):
            calls.append(kwargs)
            return '{"edits": []}'

    ctx = OptimizeContext(
        call_id="test",
        config={"rrsi_feedback": json.dumps(feedback)},
        model=CountingModel(),
        record=lambda *_: None,
    )
    with pytest.raises(ValueError, match="complete-review"):
        RRSIPatch("objective", max_input_chars=10).optimize(
            Workspace(), DiagnosisReport("parent", "train"), ctx
        )
    assert calls == []


@pytest.mark.parametrize("structured", [False, True])
def test_proposer_receives_full_findings_without_losing_plain_summary(structured):
    calls = []

    class RecordingModel:
        async def invoke(self, *, messages):
            calls.append(messages)
            return '{"edits": []}'

    finding = DiagnosticFinding(
        "Train task failed its check",
        "Verify intermediate results",
        ("train",),
        ("prompts/system.md",),
        ("prompt",),
        "No causal trace available",
    )
    findings = (finding,) if structured else ()
    diagnosis = DiagnosisReport("parent", "Plain summary remains available", findings)
    feedback = dict(edit_budget=1, components={"prompt": ["prompts/**"]}, untried=["prompt"])
    artifacts = {}
    ctx = OptimizeContext(
        call_id="attempt",
        config={"rrsi_feedback": json.dumps(feedback)},
        model=RecordingModel(),
        record=artifacts.__setitem__,
    )
    RRSIPatch("improve reliability").optimize(Workspace(), diagnosis, ctx)
    payload = json.loads(calls[0][1]["content"])
    assert payload["diagnosis"] == diagnosis.summary
    assert "experience_history" not in payload
    expected = (
        [
            dict(
                observation=finding.observation,
                hypothesis=finding.hypothesis,
                task_ids=["train"],
                paths=["prompts/system.md"],
                components=["prompt"],
                insufficient_evidence="No causal trace available",
            )
        ]
        if structured
        else []
    )
    assert payload["findings"] == expected
    proposal_input = artifacts.get("rrsi-proposal-input")
    assert isinstance(proposal_input, dict), "Missing rrsi-proposal-input record"
    assert proposal_input.get("messages") == calls[0]
    assert diagnosis.findings == findings


def test_proposer_receives_only_bounded_gate_experience_projection():
    calls = []

    class RecordingModel:
        async def invoke(self, *, messages):
            calls.append(messages)
            return '{"edits": []}'

    records = tuple(
        dict(
            attempt_id=f"attempt-{index}",
            parent_id="parent",
            candidate_id="child",
            status="rejected_gate",
            tasks=[{"question": "private task text"}],
            summary="untrusted task details",
            evidence={"path": "private/evidence"},
            evaluations=[
                dict(
                    evaluation_id=f"attempt-{index}:candidate-val",
                    split="val",
                    metrics={"score": 0.7},
                    complete=True,
                    coverage=1,
                    conditions_id="conditions",
                ),
                dict(evaluation_id="test-audit", split="test", metrics={"answer": 123}),
            ],
        )
        for index in range(43)
    )
    feedback = dict(edit_budget=1, components={"prompt": ["prompts/**"]}, untried=["prompt"])
    ctx = OptimizeContext(
        call_id="attempt",
        config={"rrsi_feedback": json.dumps(feedback)},
        experiences=records,
        model=RecordingModel(),
        record=lambda *_: None,
    )
    RRSIPatch("improve reliability").optimize(Workspace(), DiagnosisReport("parent", "train"), ctx)
    payload = json.loads(calls[0][1]["content"])
    history = payload["experience_history"]
    assert history["total"] == 43 and history["omitted"] == 3
    assert len(history["records"]) == 40 and history["records"][0]["attempt_id"] == "attempt-3"
    assert history["records"][0]["evaluations"][0]["metrics"] == {"score": 0.7}
    visible = json.dumps(history)
    private_values = (
        "private task text",
        "untrusted task details",
        "private/evidence",
        "test-audit",
        "answer",
    )
    assert all(secret not in visible for secret in private_values)


def test_findings_count_toward_complete_review_limit_before_model_call():
    calls = []

    class CountingModel:
        async def invoke(self, **kwargs):
            calls.append(kwargs)
            return '{"edits": []}'

    finding = DiagnosticFinding("observed", "h" * 4000, (), (), ("prompt",), "uncertain")
    feedback = dict(edit_budget=1, components={"prompt": ["prompts/**"]}, untried=["prompt"])
    ctx = OptimizeContext(
        call_id="a",
        config={"rrsi_feedback": json.dumps(feedback)},
        model=CountingModel(),
        record=lambda *_: None,
    )
    with pytest.raises(ValueError, match="complete-review"):
        RRSIPatch("objective", max_input_chars=2000).optimize(
            Workspace(), DiagnosisReport("parent", "short", (finding,)), ctx
        )
    assert calls == []


def test_structured_finding_does_not_expand_component_write_scope():
    workspace, artifacts = Workspace(), {}
    finding = DiagnosticFinding(
        "Train task failed",
        "Change a reference file",
        ("train",),
        ("reference.txt",),
        ("prompt",),
        "Reference is observable only",
    )
    edit = dict(
        component="prompt",
        hypothesis=finding.hypothesis,
        operation=dict(op="write", path="reference.txt", content="not allowed"),
    )
    feedback = dict(edit_budget=1, components={"prompt": ["prompts/**"]}, untried=["prompt"])
    ctx = OptimizeContext(
        call_id="a",
        config={"rrsi_feedback": json.dumps(feedback)},
        model=Model(json.dumps(dict(edits=[edit]))),
        record=artifacts.__setitem__,
    )
    with pytest.raises(ValueError, match="path does not match"):
        RRSIPatch("objective").optimize(
            workspace, DiagnosisReport("parent", "summary", (finding,)), ctx
        )
    assert workspace.files == {"prompts/system.md": b"general instruction"}
    assert "mutation-metadata" not in artifacts
