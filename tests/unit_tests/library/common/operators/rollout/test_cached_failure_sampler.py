# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import pytest

from corsi.contracts.models import CachedRollout, OperatorContext, TrainTask, VersionSummary
from library.common.operators.rollout.cached_failure_sampler import CachedFailureSampler
from tests.support.rollout_report import report

pytestmark = pytest.mark.unit


def test_failure_priority_exploration_and_exact_cache_reuse():
    tasks = tuple(TrainTask(f"t{i}", "input") for i in range(3))
    ctx = OperatorContext(
        call_id="a", config=dict(primary_metric="score", direction="maximize", seed=4)
    )
    parent = VersionSummary("parent")
    cached = CachedRollout(
        "old", "parent", ("t0", "t1", "t2"), report(scores=(1, 0, 1), costs=(20, 1, 2))
    )
    plan = CachedFailureSampler(1, 0, 1).plan_rollout(parent, tasks, (cached,), ctx)
    assert plan.task_ids == ("t1",)
    assert plan.reuse_result_id is None
    complete = CachedFailureSampler(3, 0, 1).plan_rollout(
        parent,
        tasks,
        (cached, CachedRollout("latest", "parent", cached.task_ids, cached.report)),
        ctx,
    )
    assert complete.reuse_result_id == "latest"
    random = CachedFailureSampler(2, 1, 1)
    assert random.plan_rollout(parent, tasks, (), ctx) == random.plan_rollout(
        parent, tasks, (), ctx
    )
    assert len(random.plan_rollout(parent, tasks, (cached,), ctx).task_ids) == 2
