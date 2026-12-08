"""Only committed grading declarations can explain unmetered grading records."""

from copy import deepcopy

import pytest

from corsi.reports import usage

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "policy,ledger_mode,explained",
    [
        (dict(mode="none", no_model=True), "none", 1),
        (dict(mode="none", no_model=False), "none", 0),
        (None, "none", 0),
        (dict(mode="external", no_model=False), "external", 0),
        (dict(mode="none", no_model=True), "external", 0),
    ],
)
def test_explanation_uses_declaration_and_actual_grading_metering(policy, ledger_mode, explained):
    grade = dict(
        context=dict(purpose="grading_usage"), metering=ledger_mode, usage=dict(complete=False), call_count=None
    )
    target = dict(grade, context=dict(purpose="target_usage"), metering="external")
    pairwise = dict(grade, context=dict(purpose="pairwise_usage"))
    raw = dict(incomplete_usage=3, unknown_call_counts=3, incomplete_cost=3, unmetered=1)
    facts = [grade, target, pairwise]
    before = deepcopy((facts, raw))
    assert usage.explain(raw, facts, policy) == dict(
        deterministic_grading_records=explained,
        incomplete_usage=3 - explained,
        unknown_call_counts=3 - explained,
        incomplete_cost=3 - explained,
    )
    assert (facts, raw) == before


def test_shadowed_grading_aggregate_does_not_hide_unknown_target_usage():
    grade = dict(
        context=dict(purpose="grading_usage", task_id="one"),
        metering="none",
        usage=dict(complete=False),
        call_count=None,
        scope_id="judge",
    )
    target = dict(grade, context=dict(purpose="target_usage"), metering="external")
    facts = [dict(grade, granularity="detail"), dict(grade, granularity="aggregate"), target]
    raw = dict(incomplete_usage=2, unknown_call_counts=2, incomplete_cost=2)
    assert usage.explain(raw, facts, dict(mode="none", no_model=True)) == dict(
        deterministic_grading_records=1,
        incomplete_usage=1,
        unknown_call_counts=1,
        incomplete_cost=1,
    )
