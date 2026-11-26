# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Observe the real Werewolf Target while making candidate-tail overlap decisive."""
import fcntl
import json
import time

from examples.werewolf_arena.task_adapter import Target as WerewolfTarget


class Target(WerewolfTarget):
    def execute(self, snapshot_id, task, *, timeout):
        registry = self.directory / 'batch-snapshots.json'
        with registry.open('a+') as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            stream.seek(0)
            snapshots = json.loads(stream.read() or '[]')
            if snapshot_id not in snapshots:
                snapshots.append(snapshot_id)
                stream.seek(0)
                stream.truncate()
                json.dump(snapshots, stream)
                stream.flush()
            ordinal = snapshots.index(snapshot_id)
        marker = self.directory / 'second-candidate-started'
        if ordinal == 2:
            marker.touch()
        started = time.monotonic()
        if ordinal == 1 and task.task_id.endswith(('@seat-4', '@seat-5')):
            # A per-candidate scheduler cannot pass this barrier: it must admit
            # a different candidate while the first still owns its tail calls.
            deadline = started + 15
            while not marker.exists():
                if time.monotonic() > deadline:
                    raise RuntimeError('Candidate tail never shared rollout capacity')
                time.sleep(.01)
        return super().execute(snapshot_id, task, timeout=timeout)
