# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Use the existing Coordinator for generic rollout concurrency and recovery."""
import json
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

from corsi.kernel.execution.supervisor import ProcessExecutor
from corsi.kernel.scheduling import Coordinator
from corsi.kernel.evaluation.managed import ManagedEvaluation
from corsi.substrate.evaluation.evaluator import Evaluator, Task, Recovery
from tests.support.parallel_rollout import Target, Benchmark


class Facts(list):
    def __call__(self, fact):
        self.append(fact)
    def load(self, key):
        return list(self)


def setup(tmp_path, tasks):
    trace = str(tmp_path/'trace.jsonl')
    executor = ProcessExecutor(tmp_path/'executions')
    kernel = SimpleNamespace(executor=executor, _stop=lambda: None)
    coordinator = Coordinator(kernel, max_operator_calls=8, max_active_workers=4)
    executor.coordinator = coordinator
    target = dict(module='tests.support.parallel_rollout', name='Target', config=dict(trace_path=trace))
    benchmark = dict(module='tests.support.parallel_rollout', name='Benchmark', config={})
    runner = ManagedEvaluation(executor, target, benchmark)
    facts = Facts()
    evaluator = Evaluator(tuple(tasks), runner.target, runner.benchmark, facts,
        call_runner=runner, parallel_runner=coordinator.run_calls)
    return evaluator, facts, trace, coordinator


def peak(path):
    events = [json.loads(line) for line in Path(path).read_text().splitlines()]
    active = maximum = 0
    for event in sorted(events, key=lambda event: event['at']):
        active += 1 if event['kind'] == 'start' else -1
        maximum = max(maximum, active)
    return maximum, events


@pytest.mark.parametrize('kind,parallelism', [('numeric',4),('document',2)])
def test_task_independent_parallelism_order_and_completed_reuse(tmp_path, kind, parallelism):
    tasks = [Task(str(i),str(i),'val',dict(data=i if kind=='numeric' else 'x'*i,
        delay=1.5+(3-i%4)*.05)) for i in range(8)]
    evaluator, facts, trace, _ = setup(tmp_path, tasks)
    options = dict(run_id='run',evaluation_id='eval',snapshot_id='snapshot',split='val',
                   parallelism=parallelism,recovery=Recovery(max_retries=0),total_timeout=90)
    report = evaluator.evaluate(**options)
    assert report['complete'] and report['metrics']['score'] == 3.5
    assert [item['task_id'] for item in report['items']] == [str(i) for i in range(8)]
    actual, events = peak(trace)
    assert actual == parallelism
    assert len([e for e in events if e['kind']=='start']) == 8
    assert evaluator.evaluate(**options) == report
    assert peak(trace)[1] == events
    assert facts[0]['parallelism'] == parallelism


def test_fatal_rollout_cancels_and_reaps_inflight_peers(tmp_path):
    tasks = [Task(str(i),str(i),'val',dict(data=i,delay=.3 if i==0 else 15,fatal=i==0)) for i in range(4)]
    evaluator, _, _, coordinator = setup(tmp_path,tasks)
    started=time.monotonic()
    report=evaluator.evaluate(run_id='run',evaluation_id='fatal',snapshot_id='s',split='val',
        parallelism=4,recovery=Recovery(max_retries=0),total_timeout=30)
    # Completeness follows the current grading protocol; fatal transport is
    # recorded separately and the kernel rejects it before admission.
    assert len(report['items'])==4
    assert any(call.get('fatal') for item in report['items'] for call in item['calls'])
    assert any(item['status'] != 'graded' for item in report['items'])
    assert time.monotonic()-started < 15
    assert not coordinator.executions
    results = list((tmp_path/'executions').rglob('result.json'))
    assert results


def test_shared_resource_slots_bound_unrelated_processes(tmp_path):
    trace=tmp_path/'slots.jsonl'
    processes=[]
    script='from tests.support.parallel_rollout import slot_job; import sys; slot_job(sys.argv[1],4,sys.argv[2],sys.argv[3])'
    for i in range(8):
        processes.append(subprocess.Popen([sys.executable,'-c',script,str(tmp_path/'pool'),str(trace),
                                          ('formal-' if i%2 else 'local-')+str(i)]))
    try:
        for process in processes:
            assert process.wait(timeout=30)==0
    finally:
        for process in processes:
            if process.poll() is None:
                process.kill(); process.wait()
    actual, events=peak(trace)
    assert 1 < actual <= 4 and len(events)==16


def test_rollout_and_optimize_limits_are_independent(tmp_path):
    from examples.werewolf_arena.managed import recipe,TASK
    config=recipe(TASK,optimizer_workers=8,rollout_workers=4)
    assert config['orchestrator']['config']['optimization_workers']==8
    assert config['orchestrator']['config']['rollout_workers']==4
    assert config['target']['adapter']['config']['resource_slots']==4
    for agent in config['orchestrator']['operators']['optimize']['config']['role_agents'].values():
        assert agent['args'][agent['args'].index('--resource-slots')+1]=='4'
