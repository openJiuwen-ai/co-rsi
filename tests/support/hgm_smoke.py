# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Deterministic text Target for the HGM SearchQA smoke."""

from pathlib import Path

from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from tests.support.recipe_components import Target as BaseTarget


class Target(BaseTarget):
    def execute(self, snapshot_id, task, *, timeout):
        store = SnapshotStore(Path(self.runtime["directory"]), FileRules(lambda _: True, "hgm-smoke"))
        content = store.load(snapshot_id).files["solver.py"].content
        answer = "42" if b"# optimized" in content or task.task_id == "train-0" else "incorrect"
        return dict(status="completed", answer=answer, output=None, elapsed=0.0)
