# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Prepare the requirements declared by the selected orchestration entry."""

from copy import deepcopy
from dataclasses import dataclass

from .assembly import assemble, load


@dataclass(frozen=True)
class PreparedOrchestration:
    binding: object
    identity: dict
    per_task_scores: bool


def prepare(*, flow, operators, tasks, model, evaluation_options, implementation):
    use, config = flow["use"], deepcopy(flow["config"])
    config, identity, scores = load(use).prepare(
        config,
        operators=operators,
        tasks=tasks,
        model=model,
        evaluation_options=evaluation_options,
        implementation=implementation,
    )
    return PreparedOrchestration(assemble(use, config), identity, scores)
