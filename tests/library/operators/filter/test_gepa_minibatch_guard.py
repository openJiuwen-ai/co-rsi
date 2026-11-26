# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""GEPA screening consumes one bound candidate probe and the parent rollout."""

import json
from unittest.mock import Mock

import pytest

from corsi.contracts.interfaces import FilterContext
from corsi.contracts.models import ScopeView
from corsi.contracts.validation import InvalidEvaluationResult
from corsi.substrate.metering.llm_meter import BudgetExhausted
from library.operators.filter.gepa_minibatch_guard import GEPAMinibatchGuard
from tests.support.advanced_operators import report

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "criterion,parent_scores,child_scores,accepted",
    [
        ("strict_improvement", (0, 0), (1, 0), True),
        ("strict_improvement", (1, 0), (1, 0), False),
        ("improvement_or_equal", (1, 0), (1, 0), True),
        ("improvement_or_equal", (1, 0), (0, 0), False),
    ],
)
def test_bound_probe_reuses_parent_and_preserves_acceptance(
    criterion, parent_scores, child_scores, accepted
):
    probe = Mock()
    probe.run.return_value = report("child", scores=child_scores)
    ctx = FilterContext(
        call_id="a",
        probe=probe,
        inputs=dict(candidate_values={"prompt": "new"}, reference_values=[{"prompt": "old"}]),
        config=dict(
            primary_metric="score",
            direction="maximize",
            population=json.dumps(dict(acceptance_criterion=criterion)),
        ),
    )
    decision = GEPAMinibatchGuard().check(
        ScopeView("parent", {}),
        ScopeView("child", {}),
        (),
        report("parent", scores=parent_scores),
        ctx,
    )
    assert decision.accepted is accepted
    assert "Train minibatch gain=" in decision.reason
    probe.run.assert_called_once_with("child", ("t0", "t1"))


@pytest.mark.parametrize(
    "failure", ["snapshot", "conditions", "split", "incomplete", "failed", "budget", "facility"]
)
def test_probe_failure_cannot_become_low_gain_rejection(failure):
    probe = Mock()
    child = report("child")
    expected = InvalidEvaluationResult
    if failure == "snapshot":
        # A valid report for the wrong snapshot still violates the association.
        child = report("foreign")
    elif failure == "conditions":
        child["conditions"]["seed"] = 99
    elif failure == "split":
        child["split"] = "val"
    elif failure in ("incomplete", "failed"):
        child["items"][0].update(
            status="error", scores=dict(score=0, target_cost=0), score_source="failure"
        )
        child.update(valid=1, errors=1, failure_scored=1, coverage=0.5)
        child["metrics"] = dict(score=0, target_cost=1)
        if failure == "incomplete":
            child["conditions"]["require_all_graded"] = True
            child["complete"] = False
    elif failure == "budget":
        expected = BudgetExhausted
        probe.run.side_effect = BudgetExhausted("budget_exhausted")
    else:
        expected = RuntimeError
        probe.run.side_effect = RuntimeError("probe facility unavailable")
    probe.run.return_value = child
    ctx = FilterContext(
        call_id="a",
        probe=probe,
        inputs=dict(candidate_values={"prompt": "new"}, reference_values=[{"prompt": "old"}]),
        config=dict(
            primary_metric="score",
            direction="maximize",
            population=json.dumps(dict(acceptance_criterion="strict_improvement")),
        ),
    )
    with pytest.raises(expected):
        GEPAMinibatchGuard().check(
            ScopeView("parent", {}), ScopeView("child", {}), (), report(), ctx
        )
