# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Three independent sibling proposals, including one invalid model output."""

import json
from types import SimpleNamespace

from tests.support.method_operators import OfflineModel as BaseModel
from tests.support.recipe_components import Usage


class Model(BaseModel):
    async def invoke(self, *, messages):
        data = json.loads(messages[1]["content"])
        if "rollout" in data:
            return await super().invoke(messages=messages)
        previous = [json.loads(line) for line in self.log.read_text().splitlines()]
        slot = sum("rollout" not in json.loads(m[1]["content"]) for m in previous)
        operation = dict(
            op="write",
            path="prompts/system.md",
            content="Check edge cases" if slot == 0 else "A different strategy",
        )
        if slot == 1:
            operation["path"] = "outside.txt"
        with self.log.open("a") as stream:
            stream.write(json.dumps(messages) + "\n")
        return SimpleNamespace(
            content=json.dumps(dict(operations=[operation])),
            usage_metadata=Usage(),
            response_model="offline",
        )
