# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Score a candidate batch on one shared full or sampled Train task set."""

import random

from corsi.contracts.interfaces import BatchScoreOperator
from corsi.substrate.configuration import fields, integer


class FullTrainBatchScorer(BatchScoreOperator):
    retry_safe = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        result = fields(config, dict(sample_size=None))
        cls(**result)
        return result

    def __init__(self, sample_size=None):
        if sample_size is not None:
            integer(sample_size, "sample_size", 1)
        self.sample_size = sample_size

    def plan_scores(self, candidates, train_tasks, ctx):
        ids = [t.task_id for t in train_tasks]
        if self.sample_size is not None and self.sample_size < len(ids):
            ids = random.Random(ctx.config["seed"]).sample(ids, self.sample_size)
        return dict(task_ids=ids)
