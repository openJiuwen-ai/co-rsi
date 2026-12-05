# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Deterministic measured target, benchmark and model for advanced operator tests."""

import copy
import json
from pathlib import Path
from types import SimpleNamespace

from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from tests.support.recipe_components import Benchmark as BaseBenchmark
from tests.support.recipe_components import OfflineModel as BaseModel
from tests.support.recipe_components import Target as BaseTarget
from tests.support.recipe_components import Usage
from tests.support.rollout_report import METRICS


class Target(BaseTarget):
    def execute(self, snapshot_id, task, *, timeout):
        directory = Path(self.runtime["directory"])
        store = SnapshotStore(directory, FileRules(lambda _: True, "test"))
        source = store.load(snapshot_id).files["solver.py"].content
        # The fixture's target output depends on the actual immutable candidate.
        value = 2 if b"return 2" in source else 1
        with (directory / "target-calls.jsonl").open("a") as stream:
            stream.write(
                json.dumps(
                    dict(snapshot=snapshot_id, task=task.task_id, repetition=task.repetition)
                )
                + "\n"
            )
        return dict(status="completed", output=value, elapsed=0.01)


class Benchmark(BaseBenchmark):
    metrics = METRICS

    def grade(self, task, output, *, timeout):
        value = output["payload"]
        return dict(scores=dict(score=value, target_cost=3 - value), artifacts=[])


class OfflineModel(BaseModel):
    async def invoke(self, *, messages):
        with self.log.open("a") as stream:
            stream.write(json.dumps(messages) + "\n")
        data = json.loads(messages[1]["content"])
        if "rollout" in data:
            response = dict(
                summary="Observed score leaves room for improvement",
                findings=[
                    dict(
                        observation="Train score is recorded",
                        hypothesis="Return value can be improved",
                        task_ids=[data["rollout"]["items"][0]["task_id"]],
                        paths=["solver.py"],
                        components=["solver"],
                        insufficient_evidence="No call-level causal trace",
                    )
                ],
            )
        else:
            response = dict(
                operations=[
                    dict(op="write", path="solver.py", content="def solve():\n    return 2\n")
                ]
            )
        return SimpleNamespace(
            content=json.dumps(response), usage_metadata=Usage(), response_model="offline"
        )


def advanced_config(config):
    config = copy.deepcopy(config)
    module = "tests.support.advanced_pipeline"
    config["target"]["adapter"] = dict(module=module, name="Target")
    config["evaluation"]["benchmark"] = dict(
        module=module, name="Benchmark", config=dict(log="prepare.log")
    )
    config["worker"]["client"] = dict(module=module, name="OfflineModel")
    components = {"solver": ["solver.py"]}
    config["orchestrator"]["operators"] = dict(
        select=dict(use="pareto_selector", config=dict(cost_metric="target_cost")),
        rollout=dict(
            use="cached_failure_sampler",
            config=dict(sample_size=1, exploration_fraction=0.2, success_threshold=2),
        ),
        diagnose=dict(use="structured_rca_diagnoser", config=dict(components=components)),
        optimize=dict(
            use="targeted_component_mutator",
            config=dict(objective="Improve the target score", components=components),
        ),
        filter=dict(
            use="novelty_and_minibatch_guard",
            config=dict(similarity_threshold=1, sample_size=1, min_gain=0, syntax_check=True),
        ),
        gate=dict(
            use="retention_cost_gate",
            config=dict(
                cost_metric="target_cost",
                success_threshold=1,
                min_retention=1,
                min_gain=0,
                max_cost=2,
            ),
        ),
    )
    return config
