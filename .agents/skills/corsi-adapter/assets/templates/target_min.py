# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Offline Target example: read a snapshot-owned answer, with no private data."""

from corsi.substrate.snapshot_store import FileRules, SnapshotStore

from corsi.substrate.configuration import fields


class MinimalTarget:
    execution_timeout = 5
    retry_safe = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    @classmethod
    def from_runtime(cls, config, runtime):
        value = cls()
        value.directory = runtime["directory"]
        return value

    def execute(self, snapshot_id, task, *, timeout):
        if timeout <= 0:
            raise TimeoutError("Target deadline expired")
        store = SnapshotStore(
            self.directory, FileRules(lambda path: path == "answer.txt", "minimal-answer")
        )
        snapshot = store.load(snapshot_id)
        return dict(
            status="completed",
            output=snapshot.files["answer.txt"].content.decode().strip(),
            elapsed=0.0,
        )
