# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Build the recorded rollout envelope for policy and integration tests."""

import copy

from corsi.contracts.benchmark import metric

METRICS = {
    "score": metric("Score", "Synthetic task score", unit="count", failure_score=0, format="number"),
    "target_cost": metric(
        "Target cost",
        "Synthetic execution time",
        unit="ms",
        direction="minimize",
        failure_score=0,
        format="number",
    ),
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
            primary_metric="score",
            metrics=copy.deepcopy(METRICS),
            grading_metering=dict(mode="none", no_model=True),
            execution_tokens_all_attempts=False,
            failure_scores={name: definition["failure_score"] for name, definition in METRICS.items()},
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
