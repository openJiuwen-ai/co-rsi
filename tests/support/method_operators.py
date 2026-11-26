# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Offline methods whose target score depends on actual instruction/playbook bytes."""

import json
from pathlib import Path
from types import SimpleNamespace

from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from tests.support.recipe_components import OfflineModel as BaseModel
from tests.support.recipe_components import Target as BaseTarget
from tests.support.recipe_components import Usage


class Target(BaseTarget):
    def execute(self, snapshot_id, task, *, timeout):
        directory = Path(self.runtime["directory"])
        store = SnapshotStore(directory, FileRules(lambda _: True, "method-test"))
        files = store.load(snapshot_id).files
        value = int(any(b"Check edge cases" in f.content for f in files.values()))
        with (directory / "target-calls.jsonl").open("a") as stream:
            stream.write(json.dumps(dict(snapshot=snapshot_id, split=task.split)) + "\n")
        return dict(status="completed", output=value, elapsed=0.01)


class OfflineModel(BaseModel):
    async def invoke(self, *, messages):
        with self.log.open("a") as stream:
            stream.write(json.dumps(messages) + "\n")
        data = json.loads(messages[1]["content"])
        system = messages[0]["content"]
        if "[ACE: reflect]" in system:
            response = dict(
                key_insight="Check edge cases",
                bullet_tags=[dict(id="prob-00001", tag="helpful")],
            )
        elif "[ACE: curate]" in system:
            response = dict(
                operations=[dict(type="ADD", section="general", content="Check edge cases")]
            )
        else:
            resource = data["optimization_object"]
            path = resource["paths"][0]
            if "rollout" in data:
                if "[OPRO:" in system and not data.get("history_results"):
                    response = dict(history_queries=[dict(kind="list")])
                else:
                    response = dict(
                        summary="Reusable guidance missing; history may be insufficient",
                        findings=[
                            dict(
                                observation="Public Train output missed edge cases",
                                hypothesis="Instruction may omit checks",
                                task_ids=[data["rollout"]["items"][0]["task_id"]],
                                paths=[path],
                                components=[next(iter(data["components"]))],
                                insufficient_evidence="No comparable historical scores",
                            )
                        ],
                    )
            else:
                content = next(f["content"] for f in data["files"] if f["path"] == path)
                response = dict(
                    operations=[
                        dict(op="write", path=path, content=content + "\nCheck edge cases\n"),
                    ]
                )
        return SimpleNamespace(
            content=json.dumps(response), usage_metadata=Usage(), response_model="offline"
        )
