# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Pure Gate rules (PAPER-V21)."""

import pytest

from corsi.adapters.benchmarks.paper.judge.decision import decide

pytestmark = pytest.mark.unit


def s(composite=6.0, valid=1, flag=0):
    return {"l1_composite": composite, "l1_valid": valid, "l1_dispersion_flag": flag}


PARENT = s(6.0)


@pytest.mark.parametrize(
    "cand,parent,outcome,kw,expected",
    [
        (s(7, valid=0), PARENT, "candidate_win", {}, (False, "abstain:l1_invalid")),
        (s(7), s(6, valid=0), "candidate_win", {}, (False, "abstain:l1_invalid")),
        (s(7, flag=1), PARENT, "candidate_win", {}, (False, "reject:dispersion")),
        (s(6.0), PARENT, "candidate_win", {}, (False, "reject:composite")),
        (s(5.9), PARENT, "candidate_win", {}, (False, "reject:composite")),
        (s(6.01), PARENT, "candidate_win", {}, (True, "accept;l2_reference=parent")),
        (s(7), PARENT, "tie", {}, (False, "reject:tie;l2_reference=parent")),
        (s(7), PARENT, "tie", {"accept_tie": True}, (True, "accept:tie;l2_reference=parent")),
        (
            s(7),
            PARENT,
            "position_conflict",
            {},
            (False, "abstain:position_conflict;l2_reference=parent"),
        ),
        (s(7), PARENT, "invalid", {}, (False, "abstain:invalid;l2_reference=parent")),
        (s(7), PARENT, "parent_win", {}, (False, "reject:parent_win;l2_reference=parent")),
        (s(7, flag=1), PARENT, "skipped", {}, (False, "reject:dispersion")),
        (s(6.0), PARENT, "skipped", {}, (False, "reject:composite")),
        # skipped although the Gate's L1 passes (evaluator/Gate delta mismatch): never promote without L2
        (s(6.3), PARENT, "skipped", {}, (False, "abstain:l2_skipped;l2_reference=parent")),
    ],
)
def test_gate_rules(cand, parent, outcome, kw, expected):
    assert decide(cand, parent, pairwise_outcome=outcome, **kw) == expected


def test_l1_min_delta_default_is_strict_improvement():
    assert decide(s(6.0), PARENT, pairwise_outcome="candidate_win")[1] == "reject:composite"
    assert decide(s(5.8), PARENT, pairwise_outcome="candidate_win", l1_min_delta=0.5)[0] is True
    assert (
        decide(s(5.5), PARENT, pairwise_outcome="candidate_win", l1_min_delta=0.5)[1]
        == "reject:composite"
    )


def test_malformed_inputs_raise():
    with pytest.raises(ValueError):
        decide({"l1_composite": 7}, PARENT, pairwise_outcome="tie")
    with pytest.raises(TypeError):
        decide(s(7), PARENT)  # the L2 outcome is required
    with pytest.raises(ValueError):
        decide(s(7), PARENT, pairwise_outcome="win")
    with pytest.raises(ValueError):
        decide(s(7), PARENT, pairwise_outcome=None)
    with pytest.raises(ValueError):
        decide(s(7), PARENT, pairwise_outcome="tie", l1_min_delta=-1)
