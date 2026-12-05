# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Greedy selection and deterministic tie breaking."""

import itertools

import pytest

from corsi.contracts.models import OperatorContext, VersionSummary
from library.common.operators.select.greedy_best import GreedyBest

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("direction", ["maximize", "minimize"])
def test_select_is_permutation_stable_and_prefers_latest_tie(direction):
    versions = [VersionSummary("root", 1, 0), VersionSummary("b", 1, 1), VersionSummary("a", 1, 1)]
    ctx = OperatorContext(call_id="a", config=dict(direction=direction))
    for permuted in itertools.permutations(versions):
        assert GreedyBest().select(permuted, (), ctx).parent_id == "a"
    versions.append(VersionSummary("better", 2 if direction == "maximize" else 0, 0))
    assert GreedyBest().select(versions, (), ctx).parent_id == "better"
    with pytest.raises(ValueError):
        GreedyBest().select([], (), ctx)
    with pytest.raises(ValueError):
        GreedyBest().select([VersionSummary("missing")], (), ctx)
