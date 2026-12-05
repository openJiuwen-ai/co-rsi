# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""RRSI decisions use measured costs, accepted trajectories and explicit units."""

import json

import pytest

from corsi.contracts.interfaces import FilterContext, OptimizeContext
from corsi.contracts.models import DiagnosisReport, FileChange, ScopeView
from library.algorithms.rrsi.operators._rrsi import REJECTION_REASON_LIMIT
from library.algorithms.rrsi.operators.filter.rrsi_critic import RRSICritic
from library.algorithms.rrsi.operators.optimize.rrsi_patch import RRSIPatch
from library.algorithms.rrsi.orchestrator import normalize_search
from tests.unit_tests.library.algorithms.rrsi.policy_cases import Model, Workspace


@pytest.mark.parametrize("mode", ["critic", "syntax", "domain"])
def test_normal_screening_rejections_record_bound_public_feedback(mode):
    path = "main.py" if mode == "syntax" else "prompts/system.md"
    before = b"pass\n" if mode == "syntax" else b"general instruction"
    after = b"def broken(" if mode == "syntax" else b"forbidden fixture instruction"
    parent = ScopeView("parent", {path: before})
    candidate = ScopeView("candidate", {path: after})
    edit = dict(
        component="prompt",
        hypothesis="one general mechanism",
        operation=dict(op="replace", path=path, old_text=before.decode(), new_text=after.decode()),
    )
    feedback = dict(edit_budget=1, components={"prompt": [path]}, untried=["prompt"])
    artifacts = {}
    reason = " \n" + "r" * (REJECTION_REASON_LIMIT + 50) + "\n"
    answer = json.dumps(dict(accept=False, reason=reason, components=[]))
    ctx = FilterContext(
        call_id="attempt",
        config=dict(
            rrsi_feedback=json.dumps(feedback),
            mutation_metadata=json.dumps(
                dict(schema="corsi.rrsi.proposal.v1", parent_id="parent", edits=[edit])
            ),
        ),
        model=Model(answer if mode == "critic" else RuntimeError("No model call expected")),
        record=artifacts.__setitem__,
    )
    critic = RRSICritic(deny_patterns=["forbidden"] if mode == "domain" else [])
    decision = critic.check(parent, candidate, (FileChange(path, "modified"),), {}, ctx)
    assert decision.accepted is False
    receipt = artifacts.get("filter-metadata")
    assert isinstance(receipt, dict), "Missing filter-metadata record"
    assert receipt["schema"] == "corsi.rrsi.screen.v1"
    assert receipt["parent_id"] == "parent" and receipt["candidate_id"] == "candidate"
    assert receipt["accepted"] is False and receipt["components"] == []
    assert 0 < len(receipt["reason"]) <= REJECTION_REASON_LIMIT
    if mode == "critic":
        assert receipt["reason"] == "r" * REJECTION_REASON_LIMIT
        assert receipt["reason_truncated"] is True
        assert json.loads(decision.reason)["reason"] == reason  # full original verdict retained
    else:
        assert "rrsi-critic-input" not in artifacts


def test_rejected_edit_projection_rejects_other_candidate_evidence():
    from library.algorithms.rrsi.orchestrator import _rejected_edits

    edit = dict(
        component="prompt",
        hypothesis="public hypothesis",
        operation=dict(op="replace", path="prompts/system.md", old_text="a", new_text="b"),
    )
    proposal = dict(schema="corsi.rrsi.proposal.v1", parent_id="parent", edits=[edit])
    screen = dict(
        schema="corsi.rrsi.screen.v1",
        parent_id="parent",
        candidate_id="other",
        accepted=False,
        components=[],
        reason="public reason",
        reason_truncated=False,
    )

    class Evidence:
        @staticmethod
        def artifact(call_key, name, *, max_bytes=None):
            return proposal if call_key.endswith(":optimize") else screen

    feedback = dict(edit_budget=1, components={"prompt": ["prompts/**"]}, untried=["prompt"])
    with pytest.raises(ValueError, match="identity"):
        _rejected_edits(Evidence(), "attempt", "parent", "candidate", feedback)
    screen["candidate_id"] = "candidate"
    edits, rejection = _rejected_edits(Evidence(), "attempt", "parent", "candidate", feedback)
    assert edits == [edit]
    assert rejection == dict(stage="filter", reason="public reason", reason_truncated=False)


@pytest.mark.parametrize(
    "content",
    [
        "forbidden text",
        "++forbidden text",
        "++ forbidden text",
        "+++forbidden text",
        "+++ prompts/forbidden.md",
    ],
)
def test_domain_rules_inspect_plus_prefixed_added_text_before_model_calls(content):
    path = "prompts/system.md"
    edit = dict(
        component="prompt",
        hypothesis="one general mechanism",
        operation=dict(op="replace", path=path, old_text="original", new_text=content),
    )
    artifacts = {}
    ctx = FilterContext(
        call_id="attempt",
        config=dict(
            rrsi_feedback=json.dumps(
                dict(edit_budget=1, components={"prompt": [path]}, untried=[])
            ),
            mutation_metadata=json.dumps(
                dict(schema="corsi.rrsi.proposal.v1", parent_id="parent", edits=[edit])
            ),
        ),
        model=Model(RuntimeError("Domain rejection must not call the model")),
        record=artifacts.__setitem__,
    )
    decision = RRSICritic(deny_patterns=["forbidden"]).check(
        ScopeView("parent", {path: b"original"}),
        ScopeView("candidate", {path: content.encode()}),
        (FileChange(path, "modified"),),
        {},
        ctx,
    )
    assert decision.accepted is False
    receipt = artifacts.get("filter-metadata")
    assert isinstance(receipt, dict), "Missing filter-metadata record"
    assert receipt.get("accepted") is False
    assert "rrsi-critic-input" not in artifacts


def test_domain_rules_exclude_each_file_header_but_keep_all_added_bodies():
    paths = ("prompts/first.md", "prompts/forbidden-name.md")
    edits = [
        dict(
            component="prompt",
            hypothesis="one general mechanism",
            operation=dict(op="replace", path=path, old_text="original", new_text="++safe content"),
        )
        for path in paths
    ]
    artifacts = {}
    ctx = FilterContext(
        call_id="attempt",
        config=dict(
            rrsi_feedback=json.dumps(
                dict(edit_budget=2, components={"prompt": ["prompts/**"]}, untried=[])
            ),
            mutation_metadata=json.dumps(
                dict(schema="corsi.rrsi.proposal.v1", parent_id="parent", edits=edits)
            ),
        ),
        model=Model(
            json.dumps(dict(accept=True, reason="general mechanisms", components=["prompt"]))
        ),
        record=artifacts.__setitem__,
    )
    decision = RRSICritic(deny_patterns=["forbidden"]).check(
        ScopeView("parent", {path: b"original" for path in paths}),
        ScopeView("candidate", {path: b"++safe content" for path in paths}),
        tuple(FileChange(path, "modified") for path in paths),
        {},
        ctx,
    )
    assert decision.accepted is True
    critic_input = artifacts.get("rrsi-critic-input")
    assert isinstance(critic_input, dict), "Missing rrsi-critic-input record"
    messages = critic_input.get("messages")
    assert isinstance(messages, list) and len(messages) >= 2
    content = messages[1].get("content")
    assert isinstance(content, str)
    payload = json.loads(content)
    assert payload["diff"].count("+++safe content") == 2


@pytest.mark.parametrize("write_binary", [False, True])
def test_visible_binary_files_are_explicitly_omitted_without_allowing_text_rewrites(write_binary):
    from library.common.operators.optimize.direct_llm_patch import FileOperationError

    class BinaryWorkspace(Workspace):
        def __init__(self):
            super().__init__()
            self.files["reference.bin"] = b"\xff\xfe\x00"

        def access(self, path):
            return "readonly" if path == "reference.bin" else "editable"

    workspace, artifacts = BinaryWorkspace(), {}
    edit = dict(
        component="reference" if write_binary else "prompt",
        hypothesis="one mechanism",
        operation=dict(op="write", path="reference.bin", content="replacement")
        if write_binary
        else dict(
            op="replace",
            path="prompts/system.md",
            old_text="general instruction",
            new_text="improved instruction",
        ),
    )
    feedback = dict(
        edit_budget=1,
        components={"prompt": ["prompts/**"], "reference": ["reference.bin"]},
        untried=[],
    )
    ctx = OptimizeContext(
        call_id="attempt",
        config={"rrsi_feedback": json.dumps(feedback)},
        model=Model(json.dumps(dict(edits=[edit]))),
        record=artifacts.__setitem__,
    )
    if write_binary:
        with pytest.raises(FileOperationError, match="utf-8"):
            RRSIPatch("objective").optimize(
                workspace, DiagnosisReport("parent", "Train evidence"), ctx
            )
        assert "mutation-metadata" not in artifacts
    else:
        RRSIPatch("objective").optimize(workspace, DiagnosisReport("parent", "Train evidence"), ctx)
        assert workspace.files["prompts/system.md"] == b"improved instruction"
        assert artifacts["mutation-metadata"]["edits"] == [edit]
    payload = json.loads(artifacts["rrsi-proposal-input"]["messages"][1]["content"])
    assert next(f for f in payload["files"] if f["path"] == "reference.bin") == dict(
        path="reference.bin", access="readonly", omitted="not UTF-8"
    )
    assert workspace.files["reference.bin"] == b"\xff\xfe\x00"


def test_legacy_feedback_scope_is_normalized():
    assert (
        normalize_search(dict(feedback_scope="gate_aggregates"))["feedback_scope"]
        == "val_aggregates"
    )
