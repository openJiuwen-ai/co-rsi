# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import time

import pytest

from examples.werewolf_arena.managed import recipe, TASK
from corsi.kernel.recipe import normalize_recipe
from corsi.kernel.assembly import create_run
from corsi.substrate.evaluation.evaluator import Task


@pytest.mark.usefixtures('local_component_checks')
def test_shared_werewolf_failure_stops_other_candidates_and_reaps_workers(tmp_path):
    config = recipe(TASK, rounds=1, games=6, mode='preview', optimizer_workers=2, rollout_workers=4)
    config['target']['adapter']['module'] = 'tests.support.werewolf_failure'
    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=tmp_path/'run') as run:
        kernel = run._kernel
        requests = [dict(evaluation_id='first', snapshot_id=run.root_id, split='val', tasks_override=(
            Task('fatal', 'fatal', 'val', dict(fatal=True)), Task('long', 'long', 'val', {}))),
            dict(evaluation_id='second', snapshot_id=run.root_id, split='val', tasks_override=(
            Task('other-1', 'other-1', 'val', {}), Task('other-2', 'other-2', 'val', {})))]
        started = time.monotonic()
        with pytest.raises(RuntimeError, match='Shared evaluation facility failed'):
            kernel._evaluate_many(requests, parallelism=4)
        assert time.monotonic()-started < 25  # Peers would otherwise sleep 30 seconds.
        assert kernel.coordinator.calls == [] and kernel.coordinator.executions == []
