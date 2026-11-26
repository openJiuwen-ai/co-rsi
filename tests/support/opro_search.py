# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""One deterministic OPRO trajectory: tie, improvement, regression."""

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
        mutations = sum("rollout" not in json.loads(m[1]["content"]) for m in previous)
        content = ["Try a different strategy", "Check edge cases", "A weaker strategy"][mutations]
        with self.log.open("a") as stream:
            stream.write(json.dumps(messages) + "\n")
        return SimpleNamespace(
            content=json.dumps(
                dict(operations=[dict(op="write", path="prompts/system.md", content=content)])
            ),
            usage_metadata=Usage(),
            response_model="offline",
        )
