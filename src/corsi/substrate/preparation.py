# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Run preparation resources and adapter handoff, independent of scheduling."""

import time
from typing import TypedDict

from corsi.substrate.storage.archive import Archive
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore

from .configuration import json_copy


class TargetRuntime(TypedDict):
    directory: str
    run_id: str
    root_id: str
    public_artifacts: list
    conditions: dict


class BenchmarkRuntime(TargetRuntime):
    private_artifacts: list


class PreparedBenchmark(TypedDict):
    schema_version: int
    tasks: list[dict]
    public_artifacts: list[dict]
    private_artifacts: list[dict]
    conditions: dict


class PreparationContext:
    def __init__(self, directory, run_id, execution_id, deadline):
        self.run_id, self.execution_id, self.deadline = run_id, execution_id, deadline
        store = SnapshotStore(directory, FileRules(lambda _: True, "preparation"))
        self._archive = Archive(directory, run_id, snapshots={run_id: store})

    def _path(self, path):
        if self.deadline is not None and time.time() >= self.deadline:
            raise TimeoutError("Preparation deadline reached")
        if not isinstance(path, str) or not path.startswith(("public/", "private/")):
            raise ValueError("Preparation artifacts require public/ or private/ namespace")
        return "preparation/" + path

    def write_bytes(self, path, value):
        return self._archive.write_artifact(self._path(path), value)

    def write_json(self, path, value):
        return self._archive.write_json_artifact(self._path(path), json_copy(value))

    def write_artifact(self, path, value):
        """Public array writer compatibility for the existing numerical data generator."""
        return self.write_bytes("public/" + path, value)
