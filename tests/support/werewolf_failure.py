# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Failure injection for the Werewolf shared rollout lifetime contract."""
import time

from examples.werewolf_arena.task_adapter import Target as WerewolfTarget, METRICS
from corsi.substrate.evaluation.evaluator import AdapterError


class Target(WerewolfTarget):
    def execute(self, snapshot_id, task, *, timeout):
        if task.public_input.get('fatal'):
            raise AdapterError('Controlled Werewolf rollout failure', fatal=True)
        time.sleep(30)
        return dict(status='completed', output=dict(metrics={key: 0. for key in METRICS}), elapsed=30.)
