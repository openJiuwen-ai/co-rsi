# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Native Target with public AppWorld inputs and task-bound state export."""

import json

from corsi.adapters.benchmarks.pinned_data import digest
from corsi.adapters.targets.local import LocalTarget
from corsi.contracts.benchmark import AdapterError
from corsi.substrate.storage._archive_storage import read_regular


class AppWorldTarget(LocalTarget):
    @classmethod
    def input_resources(cls, config):
        return [dict(field="appworld_python", path=config["appworld_python"], kind="file")]

    def _failure_kind(self, error, trace, **kwargs):
        if error and error.startswith("AppWorldInfrastructureError:"):
            return "configuration"
        return super()._failure_kind(error, trace, **kwargs)

    def _task_context(self, task, snapshot_id):
        context = super()._task_context(task, snapshot_id)
        execution = self.execution.get("appworld", {})
        entry = execution.get("tasks", {}).get(task.task_id)
        if not entry or (entry["content_id"], entry["split"]) != (task.content_id, task.split):
            raise AdapterError("AppWorld execution requires its prepared environment", fatal=True)
        bundles = [execution["shared"], entry["bundle"]]
        for reference in bundles:
            if digest(read_regular(self.directory, reference["path"])) != reference["sha256"]:
                raise AdapterError("Prepared AppWorld execution data changed", fatal=True)
        context["appworld"] = dict(
            bundles=[dict(path=str(self.directory / ref["path"]), sha256=ref["sha256"]) for ref in bundles],
            identity=dict(
                snapshot_id=snapshot_id, task_id=task.task_id, content_id=task.content_id, repetition=task.repetition
            ),
            conditions_id=execution["conditions_id"],
            directory=str(self.directory),
            seed=task.seed,
        )
        return context

    def execute_with_recovery(self, snapshot_id, task, *, timeout, previous_failures):
        result = super().execute_with_recovery(
            snapshot_id,
            task,
            timeout=timeout,
            previous_failures=previous_failures,
        )
        try:
            report = json.loads(result["answer"])
            identity = dict(
                snapshot_id=snapshot_id, task_id=task.task_id, content_id=task.content_id, repetition=task.repetition
            )
            if report["identity"] != identity or report["conditions_id"] != self.execution["appworld"]["conditions_id"]:
                raise ValueError("AppWorld execution report identity mismatch")
            reference = report["state"]
            if digest(read_regular(self.directory, reference["path"])) != reference["sha256"]:
                raise ValueError("AppWorld state digest mismatch")
        except (KeyError, ValueError, TypeError) as exc:
            raise AdapterError("AppWorld runner did not return official evidence", fatal=True, facts=result) from exc
        result.setdefault("artifacts", []).append(reference)
        result["result_artifacts"] = dict(appworld_state=reference)
        return result
