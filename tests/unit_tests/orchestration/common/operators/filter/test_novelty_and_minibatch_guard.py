# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import dataclasses

import pytest

from corsi.contracts.interfaces import FilterContext
from corsi.contracts.models import FileChange, ScopeView
from corsi.contracts.validation import InvalidEvaluationResult
from corsi.orchestration.operator.filter.novelty_and_minibatch_guard import NoveltyAndMinibatchGuard
from corsi.substrate.storage.change_summary import summarize_change
from tests.support.rollout_report import report

PARENT = ScopeView("parent", {"main.py": b"x = 1\n"})
CHILD = ScopeView("child", {"main.py": b"x = 2\n"})
DIFF = (FileChange("main.py", "modified"),)
CONFIG = dict(primary_metric="score", direction="maximize", seed=1)


pytestmark = pytest.mark.unit


def _child_report(snapshot="child"):
    value = report(snapshot, scores=(1, 1))
    return value


def test_same_parent_and_conditions_dedup_before_minibatch():
    rollout = report()
    history = summarize_change(PARENT, CHILD, DIFF, rollout["conditions"])
    ctx = FilterContext(
        call_id="a",
        config=CONFIG,
        history=(history,),
        inputs={"candidate_report": _child_report()},
    )
    guard = NoveltyAndMinibatchGuard(1, 2, 0, True)
    assert not guard.check(PARENT, CHILD, DIFF, rollout, ctx).accepted
    for changed in (
        dataclasses.replace(history, parent_id="other"),
        dataclasses.replace(history, conditions_id="other"),
    ):
        assert guard.check(PARENT, CHILD, DIFF, rollout, dataclasses.replace(ctx, history=(changed,))).accepted


def test_similarity_and_minibatch_facility_failures_are_distinct():
    rollout = report()
    old = summarize_change(PARENT, CHILD, DIFF, rollout["conditions"])
    history = dataclasses.replace(old, fingerprint="different")
    ctx = FilterContext(
        call_id="a",
        config=CONFIG,
        history=(history,),
        inputs={"candidate_report": _child_report()},
    )
    assert not NoveltyAndMinibatchGuard(0.8, 2, 0, False).check(PARENT, CHILD, DIFF, rollout, ctx).accepted
    bad_report = _child_report(snapshot="wrong")
    with pytest.raises((ValueError, InvalidEvaluationResult)):
        NoveltyAndMinibatchGuard(1, 2, 0, False).check(
            PARENT,
            CHILD,
            DIFF,
            rollout,
            dataclasses.replace(ctx, history=(), inputs={"candidate_report": bad_report}),
        )


def test_syntax_check_rejects_without_candidate_report():
    invalid = ScopeView("child", {"main.py": b"def invalid(:"})
    decision = NoveltyAndMinibatchGuard(1, 2, 0, True).check(
        PARENT, invalid, DIFF, report(), FilterContext(call_id="a", config=CONFIG)
    )
    assert not decision.accepted


def test_run_rejects_repeated_already_processed_snapshot_of_same_parent():
    from corsi.contracts.models import CandidateRecord, DecisionSummary, FilterInput, UnifiedDiff

    class _State:
        def __init__(self, records):
            self._records = records

        def records(self, *, tiers=(), origin_parent_id=None):
            del tiers, origin_parent_id
            return self._records

    retained_rec = CandidateRecord(
        snapshot_id="child",
        base_snapshot_id="parent",
        origin_parent_id="parent",
        step_key="s0",
        tier="retained",
        outcome="retained",
        diff_fingerprint="fp-child",
    )
    rejected_rec = CandidateRecord(
        snapshot_id="child",
        base_snapshot_id="parent",
        origin_parent_id="parent",
        step_key="s0",
        tier="scratch",
        outcome="rejected_by_filter",
        filter_trail=(DecisionSummary("guard", False, "reject", "old"),),
    )
    in_progress_rec = CandidateRecord(
        snapshot_id="child",
        base_snapshot_id="parent",
        origin_parent_id="parent",
        step_key="s0",
        tier="scratch",
        outcome="in_progress",
    )
    req = FilterInput(
        parent=PARENT,
        candidate=CHILD,
        diff=UnifiedDiff(base_snapshot_id="parent", target_snapshot_id="child", files=DIFF, patch=""),
    )
    guard = NoveltyAndMinibatchGuard(1.0, 2, 0, True)

    res_retained = guard.run(req, FilterContext(call_id="r1", config=CONFIG, state=_State((retained_rec,))))
    assert not res_retained.accepted and res_retained.action == "abort_proposal"

    res_rejected = guard.run(req, FilterContext(call_id="r2", config=CONFIG, state=_State((rejected_rec,))))
    assert not res_rejected.accepted and res_rejected.action == "abort_proposal"

    res_self = guard.run(req, FilterContext(call_id="r3", config=CONFIG, state=_State((in_progress_rec,))))
    assert res_self.accepted
