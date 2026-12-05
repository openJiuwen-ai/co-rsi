# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import dataclasses

import pytest

from corsi.contracts.models import OperatorContext, VersionSummary
from corsi.contracts.validation import InvalidOperatorOutput
from library.common.operators.select.pareto_selector import ParetoSelector
from tests.support.rollout_report import METRICS

pytestmark = pytest.mark.unit


def version(name, score, cost):
    return VersionSummary(name, score, 0, dict(target_cost=cost), METRICS, "same")


def test_frontier_excludes_dominated_versions_and_seed_is_repeatable():
    versions = (version("a", 3, 3), version("b", 2, 2), version("dominated", 1, 4))
    operator = ParetoSelector("target_cost")
    choices = set()
    for seed in range(30):
        ctx = OperatorContext(call_id="a", config=dict(direction="maximize", seed=seed))
        selection = operator.select(versions, (), ctx)
        assert selection == operator.select(tuple(reversed(versions)), (), ctx)
        choices.add(selection.parent_id)
    assert choices == {"a", "b"}


def test_minimize_and_invalid_cost_or_conditions():
    ctx = OperatorContext(call_id="a", config=dict(direction="minimize", seed=0))
    operator = ParetoSelector("target_cost")
    assert operator.select((version("a", 3, 3), version("b", 2, 2)), (), ctx).parent_id == "b"
    for bad in (
        dataclasses.replace(version("a", 1, 1), metrics={}),
        dataclasses.replace(version("a", 1, 1), conditions_id=None),
        version("a", 1, float("nan")),
        version("a", 1, -1),
    ):
        with pytest.raises(InvalidOperatorOutput):
            operator.select((bad,), (), ctx)
