# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json

import pytest

from corsi.contracts.models import OperatorContext, VersionSummary
from library.algorithms.gepa.operators.select.gepa_pareto_selector import GEPAParetoSelector
from library.algorithms.gepa.config import normalize_population

pytestmark = pytest.mark.unit


def test_specialist_selection_and_stable_best_tie():
    versions = (
        VersionSummary("root", 0.5, conditions_id="c", per_task={"a": 1, "b": 0}),
        VersionSummary("specialist", 0.4, conditions_id="c", per_task={"a": 0, "b": 0.8}),
    )
    config = normalize_population({})
    ctx = OperatorContext(
        call_id="a", config=dict(direction="maximize", population=json.dumps(config), seed=44)
    )
    assert GEPAParetoSelector().select(versions, (), ctx).parent_id == "specialist"
    config["candidate_selection_strategy"] = "current_best"
    ctx = OperatorContext(
        call_id="a", config=dict(direction="maximize", population=json.dumps(config), seed=44)
    )
    assert GEPAParetoSelector().select(versions, (), ctx).parent_id == "root"
