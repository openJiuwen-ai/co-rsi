# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Unit tests for DGM configuration, archive selection and Train-only reflection."""

import json
import math
import random
from types import SimpleNamespace

import pytest

from corsi.contracts.models import OperatorContext, ScopeView, VersionSummary
from corsi.substrate.configuration import ConfigurationError
from library.algorithms.dgm.config import normalize_config, prepare, staged_task_subsets, validate_loop
from library.algorithms.dgm.operators import (
    DGMArchiveSelector,
    DGMDiagnose,
    choose_entry,
    choose_parents,
    parent_weights,
    score_weight,
)

pytestmark = pytest.mark.unit


def test_normalize_config_defaults_and_validation():
    cfg = normalize_config({})
    assert cfg["choose_method"] == "score_child_prop"
    assert cfg["update_archive"] == "keep_all"
    assert cfg["max_generation"] == 10
    assert cfg["selfimprove_size"] == 2

    with pytest.raises(ConfigurationError, match="choose_method"):
        normalize_config({"choose_method": "invalid"})
    with pytest.raises(ConfigurationError, match="update_archive"):
        normalize_config({"update_archive": "drop_all"})
    with pytest.raises(ConfigurationError, match="meta_entry_prob"):
        normalize_config({"meta_entry_prob": 1.5})
    with pytest.raises(ConfigurationError, match="shallow_eval"):
        normalize_config({"shallow_eval": "yes"})
    with pytest.raises(ConfigurationError, match="post_improve_diagnose"):
        normalize_config({"post_improve_diagnose": 1})

    cfg = normalize_config({"selfimprove_size": 3, "selfimprove_workers": 2})
    validate_loop(cfg, {"concurrency": {"max_operator_calls": 2, "max_active_workers": 2}})
    with pytest.raises(ValueError, match="concurrency"):
        validate_loop(cfg, {"concurrency": {"max_operator_calls": 1, "max_active_workers": 2}})


def test_prepare_requires_train_and_val_splits():
    train_only = [SimpleNamespace(task_id="t1", split="train")]
    with pytest.raises(ValueError, match="Train and Validation"):
        prepare({}, tasks=train_only)
    both = [
        SimpleNamespace(task_id="t1", split="train"),
        SimpleNamespace(task_id="v1", split="val"),
    ]
    cfg, _, _ = prepare({"max_generation": 3}, tasks=both)
    assert cfg["max_generation"] == 3


def test_staged_task_subsets():
    tasks = [f"t{i}" for i in range(12)]
    small, med, full = staged_task_subsets(
        tasks, normalize_config({"small_eval_size": 3, "medium_eval_size": 7})
    )
    assert small == ("t0", "t1", "t2")
    assert med == ("t3", "t4", "t5", "t6")
    assert full == ("t7", "t8", "t9", "t10", "t11")

    small_s, med_s, full_s = staged_task_subsets(
        tasks, normalize_config({"small_eval_size": 3, "shallow_eval": True})
    )
    assert small_s == ("t0", "t1", "t2")
    assert med_s == ()
    assert full_s == ()

    small_nf, med_nf, full_nf = staged_task_subsets(
        tasks, normalize_config({"small_eval_size": 3, "medium_eval_size": 7, "no_full_eval": True})
    )
    assert small_nf == ("t0", "t1", "t2")
    assert med_nf == ("t3", "t4", "t5", "t6")
    assert full_nf == ()


def test_parent_selection_weights_and_methods():
    assert math.isclose(score_weight(0.5), 0.5, rel_tol=1e-9)
    assert score_weight(0.8) > score_weight(0.2)

    archive = [
        dict(snapshot_id="root", score=0.5, children_count=3),
        dict(snapshot_id="child-a", score=0.5, children_count=0),
        dict(snapshot_id="child-b", score=0.9, children_count=1),
    ]
    weights = parent_weights(archive, "score_child_prop")
    assert weights[1] > weights[0]  # fewer children gets higher weight at equal score
    assert weights[2] > weights[0]

    assert choose_parents(archive, 2, method="best", rng=random.Random(1)) == ["child-b", "root"]
    assert choose_parents(archive, 2, method="no_darwin", rng=random.Random(1)) == ["child-b"]

    first = choose_parents(archive, 4, method="score_child_prop", rng=random.Random(7))
    second = choose_parents(archive, 4, method="score_child_prop", rng=random.Random(7))
    assert first == second


def test_choose_entry_meta_and_unresolved():
    info = dict(
        empty_ids=["e1", "e2"],
        unresolved_ids=["u1", "u2"],
        resolved_ids=["r1"],
        has_context_length_error=True,
    )
    assert choose_entry(info, enable_meta_entries=False, meta_entry_prob=1.0, rng=random.Random(0)) in {"u1", "u2"}
    assert (
        choose_entry(info, enable_meta_entries=True, meta_entry_prob=1.0, rng=random.Random(0))
        == "solve_empty_patches"
    )


def test_dgm_archive_selector_operator():
    selector = DGMArchiveSelector(method="best", seed=42)
    versions = (
        VersionSummary("v0", 0.2, 0),
        VersionSummary("v1", 0.8, 1),
    )
    ctx = OperatorContext(call_id="a1", config={}, inputs={})
    selection = selector.select(versions, (), ctx)
    assert selection.parent_id == "v1"


def test_dgm_diagnose_parses_structured_json_and_respects_train_only():
    captured = []

    class FakeModel:
        async def invoke(self, *, messages):
            captured.append(messages)
            body = json.dumps(
                dict(
                    log_summarization="Agent missed edge case.",
                    potential_improvements=["Add self-check step", "Improve prompt clarity"],
                    improvement_proposal="Add a self-check step before returning the final answer.",
                    implementation_suggestion="Update prompts/system.md with verification instructions.",
                    problem_description="Add verification guidance to prompts/system.md.",
                )
            )
            return SimpleNamespace(content=f"```json\n{body}\n```", usage_metadata=None, response_model="fake")

    diagnoser = DGMDiagnose(max_evidence_chars=4000)
    parent = ScopeView(snapshot_id="v0", files={"prompts/system.md": b"Solve the task."})
    rollout = {
        "split": "train",
        "items": [
            {
                "task_id": "t1",
                "status": "graded",
                "scores": {"score": 0.0},
                "public_feedback": {"note": "wrong"},
                "calls": [{"stage": "execute", "result": {"output": {"answer": "bad"}}}],
            }
        ],
    }
    ctx = SimpleNamespace(
        call_id="a1",
        config={"primary_metric": "score"},
        inputs={
            "dgm": {
                "entry": "t1",
                "ancestor_patches": ["--- a/prompts/system.md\n+++ b/prompts/system.md\n+Check output."],
                "max_evidence_chars": 4000,
            }
        },
        model=FakeModel(),
        ask=None,
        record=lambda *_: None,
    )
    report = diagnoser.diagnose(parent, rollout, ctx)
    assert report.parent_snapshot_id == "v0"
    assert "self-check" in report.summary
    assert len(report.findings) == 1
    assert report.findings[0].observation == "Agent missed edge case."
    assert report.findings[0].task_ids == ("t1",)
    assert "# To Implement" in report.plan
    assert "verification guidance" in report.plan
    assert len(captured) == 1
    assert "prompts/system.md" in captured[0][0]["content"]
    assert "Ancestor Patch 1" in captured[0][0]["content"]


def test_dgm_diagnose_meta_prompt_and_post_improve_mode():
    captured = []

    class FakeModel:
        async def invoke(self, *, messages):
            captured.append(messages)
            if "Applied Candidate Patch" in messages[0]["content"]:
                body = json.dumps(
                    dict(impact="Positive", improvements="Better checks", regressions="None", score=2)
                )
            else:
                body = json.dumps(
                    dict(
                        potential_improvements=["Handle long context"],
                        improvement_proposal="Truncate oversized tool outputs.",
                        implementation_suggestion="Add truncation guard.",
                        problem_description="Guard against context overflow.",
                    )
                )
            return SimpleNamespace(content=f"```json\n{body}\n```", usage_metadata=None, response_model="fake")

    diagnoser = DGMDiagnose(max_evidence_chars=4000)
    parent = ScopeView(snapshot_id="v1", files={"prompts/system.md": b"Solve carefully."})
    meta_ctx = SimpleNamespace(
        call_id="a-meta",
        config={"primary_metric": "score"},
        inputs={"dgm": {"mode": "self_improve", "entry": "solve_contextlength", "max_evidence_chars": 4000}},
        model=FakeModel(),
        ask=None,
        record=lambda *_: None,
    )
    meta_report = diagnoser.diagnose(parent, {"items": []}, meta_ctx)
    assert "context overflow" in meta_report.plan
    assert "Input is too long" in captured[0][1]["content"]

    post_ctx = SimpleNamespace(
        call_id="a-post",
        config={"primary_metric": "score"},
        inputs={
            "dgm": {
                "mode": "post_improve",
                "entry": "t1",
                "candidate_patch": "+Add check",
                "before_rollout": {"items": []},
                "max_evidence_chars": 4000,
            }
        },
        model=FakeModel(),
        ask=None,
        record=lambda *_: None,
    )
    post_report = diagnoser.diagnose(parent, {"items": []}, post_ctx)
    parsed = json.loads(post_report.summary)
    assert parsed["score"] == 2
    assert "Applied Candidate Patch" in captured[1][0]["content"]


def test_dgm_diagnose_retries_on_non_json_reply():
    calls = []

    class FlakyModel:
        async def invoke(self, *, messages):
            calls.append(messages)
            if len(calls) == 1:
                return SimpleNamespace(content="not valid json", usage_metadata=None, response_model="fake")
            body = json.dumps(
                dict(
                    improvement_proposal="Retry worked",
                    implementation_suggestion="Update prompt.",
                    problem_description="Add check.",
                )
            )
            return SimpleNamespace(content=f"```json\n{body}\n```", usage_metadata=None, response_model="fake")

    diagnoser = DGMDiagnose(max_evidence_chars=4000, max_attempts=3)
    parent = ScopeView(snapshot_id="v0", files={"prompts/system.md": b"Solve."})
    ctx = SimpleNamespace(
        call_id="a-retry",
        config={"primary_metric": "score"},
        inputs={"dgm": {"entry": "solve_stochasticity", "diagnose_max_attempts": 3, "max_evidence_chars": 4000}},
        model=FlakyModel(),
        ask=None,
        record=lambda *_: None,
    )
    report = diagnoser.diagnose(parent, {"items": []}, ctx)
    assert len(calls) == 2
    assert "Retry worked" in report.summary


def test_dgm_valid_parent_filtering():
    archive = [
        dict(snapshot_id="root", score=0.2, children_count=0, valid_parent=True),
        dict(snapshot_id="broken", score=0.95, children_count=0, valid_parent=False),
    ]
    assert choose_parents(archive, 1, method="best", rng=random.Random(1)) == ["root"]
    all_invalid = [dict(node, valid_parent=False) for node in archive]
    assert choose_parents(all_invalid, 1, method="best", rng=random.Random(1)) == ["broken"]


def test_dgm_candidate_worker_error_classification():
    from corsi.adapters.workers.container import CandidateWorkerError
    from corsi.kernel.execution.supervisor import ExecutionFailed
    from library.algorithms.dgm.orchestrator import _is_candidate_worker_error

    assert _is_candidate_worker_error(CandidateWorkerError("syntax")) is True
    assert _is_candidate_worker_error(
        ExecutionFailed({"status": "failed", "failure_kind": "CandidateWorkerError", "reason": "boom"})
    ) is True
    assert _is_candidate_worker_error(
        ExecutionFailed({"status": "failed", "failure_kind": "ValueError", "reason": "infra fail"})
    ) is False
    assert _is_candidate_worker_error(ValueError("bad format")) is False
