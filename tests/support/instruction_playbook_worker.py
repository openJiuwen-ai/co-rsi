# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Script reflection, curation and instruction edits for Recipe integration."""

import json
from types import SimpleNamespace

from tests.support.recipe_components import OfflineModel as BaseModel
from tests.support.recipe_components import Usage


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
