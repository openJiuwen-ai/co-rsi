# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""RRSI decisions use measured costs, accepted trajectories and explicit units."""

import pytest

from library.algorithms.rrsi.operators._rrsi import judge, measurement
from tests.unit_tests.library.algorithms.rrsi.policy_cases import config, report


def m(s, c=100):
    return dict(score=s, cost=c, cost_unit="token")


def test_score_floor_cannot_be_compensated_by_savings():
    c = config(w_s=0, w_c=1)
    assert judge(m(0.799, 80), m(0.8), 0.8, 0.02, 0, c)["accepted"]
    result = judge(m(0.77, 1), m(0.799, 80), 0.8, 0.02, 0, c)
    assert not result["accepted"] and result["reason"] == "score_floor"
    assert not judge(m(0.8, 110), m(0.8), 0.8, 0.02, 0, c)["accepted"]
    assert not judge(m(0.8, 100), m(0.8), 0.8, 0.02, 0, c)["accepted"]


def test_gain_and_within_band_rules_have_distinct_boundaries():
    c = config(beta0=0.1, beta1=1, w_s=0, w_c=1)
    assert judge(m(0.9, 120), m(0.7), 0.7, 0.02, 0, c)["accepted"]
    assert not judge(m(0.9, 140), m(0.7), 0.7, 0.02, 0, c)["accepted"]
    with pytest.raises(ValueError, match="positive"):
        judge(m(0.9), m(0.7, 0), 0.7, 0.02, 0, c)
    with pytest.raises(ValueError, match="units"):
        judge(dict(m(0.9), cost_unit="second"), m(0.7), 0.7, 0.02, 0, c)


def test_zero_cost_is_recorded_but_cannot_become_the_next_parent():
    c = config()
    zero = measurement(report(metrics=dict(score=0.7, tokens=0)), c, "score", "maximize")
    assert zero["cost"] == 0
    verdict = judge(zero, m(0.5), 0.5, 0.02, 0, c)
    assert verdict["accepted"] is False
    assert verdict["reason"] == "nonpositive_candidate_cost"
    assert verdict["delta_cost"] == -1
    assert judge(m(0.6, 100), m(0.5), 0.5, 0.02, 0, c)["accepted"]
    assert judge(m(0.8, 70), m(0.6, 100), 0.6, 0.02, 0, c)["accepted"]


@pytest.mark.parametrize(
    "change",
    [
        dict(complete=False),
        dict(coverage=0.5),
        dict(items=[dict(status="failure_scored")]),
        dict(metrics=dict(score=0.8)),
        dict(metrics=dict(score=1.1, tokens=100)),
        dict(metrics=dict(score=0.8, tokens=float("nan"))),
    ],
)
def test_missing_or_failed_cost_is_not_a_cheap_measurement(change):
    with pytest.raises(ValueError):
        measurement(report(**change), config(), "score", "maximize")
