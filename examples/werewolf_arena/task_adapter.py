# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Task-owned native harness execution and balanced faction win-rate grading."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import sys
import time

from corsi.substrate.configuration import fields
from corsi.substrate.process.supervision import ProcessRun
from corsi.substrate.storage.snapshot_store import SnapshotStore, FileRules
from .game import LANES
from corsi.substrate.process.slots import resource_slot

METRICS = {lane['id'] + '.balanced_win_rate': dict(unit='rate', direction='maximize',
    aggregation='mean', zero_is_failure=False) for lane in LANES}
FAILURE = dict.fromkeys(METRICS, 0.)


class Target:
    retry_safe = True
    execution_timeout = 3630

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        result = fields(config, dict(mode='native', decision_seconds=120, game_seconds=3600,
                                    resource_directory=None, resource_slots=1))
        if result['mode'] not in ('preview', 'native') or min(result['decision_seconds'], result['game_seconds']) <= 0:
            raise ValueError('Invalid task mode or game limits')
        return result

    @classmethod
    def from_runtime(cls, config, runtime):
        value = cls()
        value.config, value.directory = cls.normalize_config(config, base_dir=None), Path(runtime['directory'])
        return value

    def execute(self, snapshot_id, task, *, timeout):
        started = time.monotonic()
        started_at = time.time()
        group = task.public_input.get('optimization_group')
        if not group:
            raise ValueError('Formal matches require the managed group plan')
        key = hashlib.sha256((snapshot_id + task.content_id).encode()).hexdigest()
        evidence = self.directory / 'task-evidence' / key
        evidence.mkdir(parents=True, exist_ok=True)
        payload = dict({k:v for k,v in self.config.items() if k not in ('resource_directory','resource_slots')},
                       group=group, cohort=task.public_input['cohort'], output=str(evidence))
        store = SnapshotStore(self.directory, FileRules(lambda _: True, 'werewolf-task'), create=False)
        run = ProcessRun()
        with resource_slot(self.config['resource_directory'], self.config['resource_slots'],
                           deadline=started+timeout), store.materialize(store.load(snapshot_id)) as workspace:
            admitted_at = time.time()
            remaining = timeout-(time.monotonic()-started)
            payload['game_seconds'] = min(payload['game_seconds'], remaining)
            stdout, _ = asyncio.run(run.execute([sys.executable, str(workspace / 'context/tools/match.py')],
                json.dumps(payload).encode(), cwd=workspace, env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'),
                timeout=remaining, output_limit=1024*1024, fail_on_output_limit=True))
        if run.process.returncode or not run.state.get('scope_closed'):
            raise RuntimeError('Task match failed or cleanup unconfirmed')
        output = json.loads(stdout)
        if set(output['metrics']) != set(METRICS) or output['mode'] != self.config['mode']:
            raise ValueError('Task output has wrong metric or execution identity')
        (evidence / 'summary.json').write_text(json.dumps(dict(snapshot=snapshot_id,
            group=group, output=output, lifecycle=run.state, started_at=started_at,
            admitted_at=admitted_at, finished_at=time.time())))
        return dict(status='completed', output=output, elapsed=time.monotonic()-started)


class Benchmark:
    retry_safe = True
    grading_timeout = 10
    grader_id, runtime_id = 'werewolf-balanced-v2', 'werewolf-six-guard-official-codex-v3'
    metrics, failure_scores = METRICS, FAILURE

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, dict(cohorts=4))

    @classmethod
    def prepare(cls, config, context):
        cohorts = cls.normalize_config(config, base_dir=None)['cohorts']
        if type(cohorts) is not int or cohorts < 1:
            raise ValueError('cohorts must be positive')
        return dict(schema_version=1, tasks=[dict(task_id=f'werewolf-{split}-{i}',
            content_id=f'werewolf-v2-{split}-{i}', split=split, public_input=dict(cohort=i))
            for split in ('train', 'val') for i in range(cohorts if split == 'val' else 1)],
            public_artifacts=[], private_artifacts=[], conditions=dict(grader_id=cls.grader_id,
            runtime_id=cls.runtime_id, metrics=METRICS, failure_scores=FAILURE,
            execution=dict(cohorts=cohorts), grading={}))

    @classmethod
    def from_runtime(cls, config, runtime):
        return cls()

    def grade(self, task, output, *, timeout):
        return output['output']['metrics']

    def aggregate(self, scores):
        return {key: sum(row[key] for row in scores)/len(scores) for key in METRICS}
