# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json

import pytest

from corsi.contracts.models import OperatorContext, TrainTask
from library.algorithms.gepa.operators.rollout.gepa_minibatch_sampler import GEPAMinibatchSampler
from library.algorithms.gepa.config import budget, normalize_population

pytestmark = pytest.mark.unit


def test_defaults_budget_and_padded_epoch():
    config = normalize_population({})
    assert budget(config, 6, 3) == (100, 9, None)
    config["num_epochs"] = 1
    tasks = tuple(TrainTask(str(i), "") for i in range(6))
    plans = [
        GEPAMinibatchSampler()
        .plan_rollout(
            None,
            tasks,
            (),
            OperatorContext(call_id="a", config=dict(population=json.dumps(config), step=i)),
        )
        .task_ids
        for i in range(3)
    ]
    assert len(plans) == 3 and all(len(p) == 3 for p in plans)
    assert set(plans[0]) | set(plans[1]) == {str(i) for i in range(6)}
    with pytest.raises(ValueError):
        normalize_population(dict(use_merge=True))


def test_full_pool_iterations_are_capped_without_changing_minibatch():
    config = normalize_population(dict(num_epochs=1, max_iterations=3))
    assert budget(config, 400, 200) == (818, 206, 3)
