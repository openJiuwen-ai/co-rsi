# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json
import random

from corsi.contracts.models import RolloutPlan
from corsi.substrate.configuration import fields
from library.common.operators.rollout.full_or_random_sampler import FullOrRandomSampler


class ACETaskStreamSampler(FullOrRandomSampler):
    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    def __init__(self):
        super().__init__()

    def plan_rollout(self, parent, train_tasks, cached_results, ctx):
        config = json.loads(ctx.config["ace"])
        size = config["batch_size"]
        batches = (len(train_tasks) + size - 1) // size
        epoch, index = divmod(ctx.config.get("component_step", ctx.config["step"]), batches)
        tasks = list(train_tasks)
        if config["mode"] == "offline":
            random.Random(config["seed"] + epoch).shuffle(tasks)
        return RolloutPlan(tuple(t.task_id for t in tasks[index * size:(index + 1) * size]))
