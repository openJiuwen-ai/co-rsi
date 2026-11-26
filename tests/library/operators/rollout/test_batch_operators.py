# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Scoring operators choose shared tasks; the orchestrator owns candidate count."""

import pytest

from corsi.contracts.models import OperatorContext, TrainTask
from library.operators.score.full_train_batch_scorer import FullTrainBatchScorer

pytestmark = pytest.mark.unit


def test_full_and_sampled_scores_use_one_deterministic_task_set():
    tasks = tuple(TrainTask(f"t{i}", "task") for i in range(5))
    ctx = OperatorContext(call_id="batch", config=dict(seed=42))
    assert FullTrainBatchScorer().plan_scores(("a", "b"), tasks, ctx)["task_ids"] == [
        t.task_id for t in tasks
    ]
    scorer = FullTrainBatchScorer(2)
    plan = scorer.plan_scores(("a", "b"), tasks, ctx)
    assert len(plan["task_ids"]) == 2
    assert plan == scorer.plan_scores(("a", "b"), tasks, ctx)
