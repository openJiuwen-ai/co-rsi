# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Task-independent fixtures for managed concurrent evaluation."""
import json
import os
import time
from pathlib import Path

from corsi.substrate.evaluation.evaluator import AdapterError
from corsi.substrate.process.slots import resource_slot


def trace(path, kind, task):
    descriptor = os.open(path, os.O_WRONLY|os.O_CREAT|os.O_APPEND, 0o600)
    try:
        os.write(descriptor, (json.dumps(dict(kind=kind, task=task, at=time.monotonic()))+'\n').encode())
    finally:
        os.close(descriptor)


class Target:
    execution_timeout = 20
    def __init__(self, trace_path):
        self.trace_path = trace_path

    def execute(self, snapshot_id, task, *, timeout):
        trace(self.trace_path, 'start', task.task_id)
        try:
            time.sleep(task.public_input.get('delay', .5))
            if task.public_input.get('fatal'):
                raise AdapterError('controlled fatal', fatal=True)
            data = task.public_input['data']
            # Same Target interface for unrelated scalar and document tasks.
            score = len(data) if isinstance(data, str) else data
            return dict(status='completed', output=score, elapsed=.001)
        finally:
            trace(self.trace_path, 'end', task.task_id)


class Benchmark:
    grading_timeout = 20
    grader_id, runtime_id = 'generic-parallel-grader', 'generic-task-runtime'
    metrics = dict(score=dict(unit='number', direction='maximize', aggregation='mean', zero_is_failure=True))
    failure_scores = dict(score=0.)
    def grade(self, task, output, *, timeout):
        return dict(score=float(output['output']))
    def aggregate(self, scores):
        return dict(score=sum(s['score'] for s in scores)/len(scores))


def slot_job(directory, capacity, path, label):
    with resource_slot(directory, capacity, deadline=time.monotonic()+20):
        trace(path, 'start', label)
        time.sleep(.4)
        trace(path, 'end', label)
