# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Evaluate the source snapshot itself, without generating a new implementation."""

import time
import uuid
from pathlib import Path

from corsi.adapters.shared.project_bundle import digest, pack
from corsi.substrate.configuration import fields, text
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore


class CannBenchProduct:
    metering = "none"
    retry_safe = True
    execution_timeout = 60

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        result = fields(config, {}, ("operator",))
        text(result["operator"], "operator")
        return result

    @classmethod
    def from_runtime(cls, config, runtime):
        if runtime["conditions"].get("fixed_operator") != config["operator"]:
            raise ValueError("Target operator differs from benchmark")
        return cls(runtime["directory"], config["operator"])

    def __init__(self, directory, operator):
        self.directory, self.operator = Path(directory), operator

    def execute(self, snapshot_id, task, *, timeout):
        started = time.monotonic()
        if task.public_input["spec_dir"] != self.operator:
            raise ValueError("Unexpected operator task")
        store = SnapshotStore(self.directory, FileRules(lambda _: True, "product"), create=False)
        with store.materialize_selected(snapshot_id, lambda path: path.startswith("project/")) as workspace:
            project = Path(workspace) / "project"
            if not (project / "build.sh").is_file():
                raise ValueError("Product snapshot has no project/build.sh")
            data = pack(project)
        relative = f"target-outputs/{uuid.uuid4().hex}.tar.gz"
        path = self.directory / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        reference = dict(path=relative, sha256=digest(data))
        return dict(
            status="completed",
            output=dict(
                snapshot_id=snapshot_id,
                task_id=task.task_id,
                content_id=task.content_id,
                repetition=task.repetition,
                project=reference,
            ),
            artifacts=[reference],
            elapsed=time.monotonic() - started,
        )
