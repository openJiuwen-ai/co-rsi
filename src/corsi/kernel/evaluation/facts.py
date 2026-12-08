# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Read recorded evaluation evidence without algorithm-specific policy."""

from statistics import mean

from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder


def task_scores(report, metric):
    groups = {}
    for item in report["items"]:
        groups.setdefault(item["task_id"], []).append(item["scores"][metric])
    return {task: mean(scores) for task, scores in groups.items()}


def validation_report(kernel, snapshot_id):
    records = kernel.archive.query(purpose="val", snapshot=kernel.snapshot_reference(snapshot_id))
    events = []
    for row in records:
        event = row["event"]
        metadata = event.get("metadata", {})
        if metadata.get("complete") and metadata.get("invocation") != "manual":
            events.append(event)
    return EvaluationRecorder(kernel.archive).load(events[-1]["evaluation_id"])[-1]["report"]


def metric_calls(kernel, *, through=None):
    total = 0
    for row in kernel.archive.query(kind="evaluation_recorded"):
        if through is not None and row["sequence"] > through:
            continue
        event = row["event"]
        if (
            event["purpose"] not in ("train", "val")
            or event.get("metadata", {}).get("invocation") == "manual"
            or event.get("metadata", {}).get("imported_from")
        ):
            continue
        report = EvaluationRecorder(kernel.archive).load(event["evaluation_id"])[-1]["report"]
        total += report["planned"]
    return total
