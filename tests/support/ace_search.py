# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json
from pathlib import Path
from types import SimpleNamespace

from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from library.operators.rollout.ace_task_stream_sampler import ACETaskStreamSampler
from tests.support.recipe_components import (
    Benchmark as BaseBenchmark,
)
from tests.support.recipe_components import (
    OfflineModel as BaseModel,
)
from tests.support.recipe_components import (
    Target as BaseTarget,
)
from tests.support.recipe_components import (
    Usage,
)


class Benchmark(BaseBenchmark):
    @classmethod
    def prepare(cls, config, context):
        result = super().prepare(config, context)
        train = next(t for t in result["tasks"] if t["split"] == "train")
        result["tasks"] = [t for t in result["tasks"] if t["split"] != "train"] + [
            dict(
                train,
                task_id=f"train-{i}",
                content_id=f"q{i}",
                public_input=dict(prompt=f"Question {i}"),
            )
            for i in range(2)
        ]
        return result


class Target(BaseTarget):
    def execute(self, snapshot_id, task, *, timeout):
        directory = Path(self.runtime["directory"])
        text = (
            SnapshotStore(directory, FileRules(lambda _: True, "test"))
            .load(snapshot_id)
            .files["prompts/system.md"]
            .content.decode()
        )
        if task.split == "train":
            score = int("REFLECTION FROM THE PREVIOUS ATTEMPT" in task.public_input["prompt"])
        else:
            score = int("lesson-" not in text)
        with (directory / "target-calls.jsonl").open("a") as stream:
            stream.write(
                json.dumps(dict(snapshot=snapshot_id, split=task.split, score=score)) + "\n"
            )
        return dict(status="completed", output=score, elapsed=0.01)


class Model(BaseModel):
    async def invoke(self, *, messages):
        previous = self.log.read_text().splitlines() if self.log.exists() else []
        if "[ACE: reflect]" in messages[0]["content"]:
            value = dict(
                reasoning="public feedback",
                error_identification="Missing input checks",
                root_cause_analysis="Strategy omitted a check",
                correct_approach="Check inputs",
                key_insight="Verify assumptions",
                bullet_tags=[dict(id="prob-00001", tag="helpful")],
            )
        else:
            step = 1 + sum("[ACE: curate]" in json.loads(line)[0]["content"] for line in previous)
            value = dict(
                reasoning="new lesson",
                operations=[dict(type="ADD", section="general", content=f"lesson-{step}")],
            )
        with self.log.open("a") as stream:
            stream.write(json.dumps(messages) + "\n")
        return SimpleNamespace(
            content=json.dumps(value), usage_metadata=Usage(), response_model="offline"
        )


class FailingRollout(ACETaskStreamSampler):
    def plan_rollout(self, parent, tasks, cached, ctx):
        raise ValueError("Unusable initial rollout")
