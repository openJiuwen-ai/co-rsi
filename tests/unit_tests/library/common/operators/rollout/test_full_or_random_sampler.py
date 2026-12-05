# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Full and seeded random rollout selection."""

import random

import pytest

from corsi.contracts.models import OperatorContext, TrainTask
from library.common.operators.rollout.full_or_random_sampler import FullOrRandomSampler

pytestmark = pytest.mark.unit


def test_sampler_is_local_deterministic_and_bounded():
    tasks = tuple(TrainTask(str(n), "") for n in range(10))
    ctx = OperatorContext(call_id="a", config=dict(seed=42))
    full = FullOrRandomSampler().plan_rollout(None, tasks, (), ctx)
    assert full.task_ids == tuple(str(n) for n in range(10)) and full.reuse_result_id is None
    state = random.getstate()
    first = FullOrRandomSampler(4).plan_rollout(None, tasks, (), ctx)
    assert len(first.task_ids) == len(set(first.task_ids)) == 4
    assert random.getstate() == state
    assert FullOrRandomSampler(4).plan_rollout(None, tasks, (), ctx) == first
    assert FullOrRandomSampler(100).plan_rollout(None, tasks, (), ctx) == full
    with pytest.raises(ValueError):
        FullOrRandomSampler().plan_rollout(None, (), (), ctx)
    for value in (0, -1, True, 1.5):
        with pytest.raises(ValueError):
            FullOrRandomSampler(value)
