# coding: utf-8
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

METRICS = {
    "score": dict(unit="count", direction="maximize", aggregation="mean", zero_is_failure=True),
    "target_cost": dict(unit="ms", direction="minimize", aggregation="mean", zero_is_failure=True),
}


def report(snapshot="parent", scores=(1, 0), costs=(2, 2), split="train"):
    items = [
        dict(
            task_id=f"t{i}",
            repetition=0,
            snapshot_id=snapshot,
            status="graded",
            scores=dict(score=score, target_cost=cost),
            calls=[dict(stage="execute", elapsed=cost)],
            score_source="graded",
        )
        for i, (score, cost) in enumerate(zip(scores, costs, strict=True))
    ]
    return dict(
        run_id="run",
        evaluation_id=snapshot,
        snapshot_id=snapshot,
        split=split,
        conditions=dict(
            tasks=[[i["task_id"], "content"] for i in items],
            repetitions=1,
            seed=0,
            grader="g",
            runtime="r",
            metrics=copy.deepcopy(METRICS),
            failure_scores=dict(score=0, target_cost=0),
            execution_timeout=5,
            grading_timeout=5,
        ),
        items=items,
        metrics=dict(score=sum(scores) / len(scores), target_cost=sum(costs) / len(costs)),
        complete=True,
        planned=len(items),
        valid=len(items),
        errors=0,
        cancelled=0,
        not_started=0,
        coverage=1,
        denominator=len(items),
        missing_policy="failure_score",
        failure_scored=0,
    )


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
        return dict(score=output["output"], target_cost=3 - output["output"])

    def aggregate(self, scores):
        return {name: sum(item[name] for item in scores) / len(scores) for name in self.metrics}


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
    module = "tests.support.advanced_operators"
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


class FailingProbeTarget(Target):
    def execute(self, snapshot_id, task, *, timeout):
        from corsi.substrate.evaluation.evaluator import AdapterError

        result = super().execute(snapshot_id, task, timeout=timeout)
        if task.split == "train" and result["output"] == 2:
            raise AdapterError("probe facility failure", retryable=False)
        return result
