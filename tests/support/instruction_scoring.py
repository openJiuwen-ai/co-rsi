# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""A local target scores the saved candidate's actual instruction bytes."""

import json
from pathlib import Path

from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from tests.support.recipe_components import Target as BaseTarget


class Target(BaseTarget):
    def execute(self, snapshot_id, task, *, timeout):
        directory = Path(self.runtime["directory"])
        store = SnapshotStore(directory, FileRules(lambda _: True, "method-test"))
        files = store.load(snapshot_id).files
        value = int(any(b"Check edge cases" in f.content for f in files.values()))
        with (directory / "target-calls.jsonl").open("a") as stream:
            stream.write(json.dumps(dict(snapshot=snapshot_id, split=task.split)) + "\n")
        return dict(status="completed", output=value, elapsed=0.01)
