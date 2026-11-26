# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""S_05 JSON-interoperable reports shared by operators and substrate."""

from math import isfinite
from typing import NotRequired, TypedDict


class EvaluationConditions(TypedDict):
    tasks: list[list[str]]
    repetitions: int
    seed: int | None
    grader: str
    runtime: str
    metrics: dict
    failure_scores: dict[str, float]
    execution_timeout: float
    grading_timeout: float
    require_all_graded: NotRequired[bool]
    require_all_attempted: NotRequired[bool]


class TaskEvalResult(TypedDict):
    task_id: str
    repetition: int
    snapshot_id: str
    status: str
    scores: dict[str, float]
    calls: list[dict]
    public_feedback: NotRequired[dict]


class EvalReport(TypedDict):
    run_id: str
    evaluation_id: str
    snapshot_id: str
    split: str
    conditions: EvaluationConditions
    items: list[TaskEvalResult]
    metrics: dict[str, float]
    complete: bool
    planned: int
    valid: int
    errors: int
    cancelled: int
    not_started: int
    coverage: float
    denominator: int
    missing_policy: str
    failure_scored: int


def _finite(value):
    return type(value) in (int, float) and isfinite(value)


def validate_report(report: dict) -> None:
    """Validate identities and completeness independently of result order."""
    if report["split"] not in ("train", "val", "test") or not all(
        isinstance(report[key], str) and report[key].strip()
        for key in ("run_id", "evaluation_id", "snapshot_id")
    ):
        raise ValueError("Invalid evaluation identity")
    conditions = report["conditions"]
    tasks = conditions["tasks"]
    if (
        type(conditions["repetitions"]) is not int
        or conditions["repetitions"] < 1
        or len({t[0] for t in tasks}) != len(tasks)
        or any(len(t) != 2 or not all(isinstance(v, str) and v for v in t) for t in tasks)
        or not conditions["metrics"]
    ):
        raise ValueError("Invalid evaluation conditions")
    expected = {
        (task_id, repetition)
        for task_id, _ in report["conditions"]["tasks"]
        for repetition in range(report["conditions"]["repetitions"])
    }
    actual = [(item["task_id"], item["repetition"]) for item in report["items"]]
    if (
        len(actual) != len(set(actual))
        or set(actual) != expected
        or any(item["snapshot_id"] != report["snapshot_id"] for item in report["items"])
    ):
        raise ValueError("Duplicate, extra, missing or incorrectly associated item")
    for item in report["items"]:
        if item["status"] not in ("graded", "error", "cancelled", "not_started"):
            raise ValueError("Invalid item terminal state")
        if item["status"] == "graded" and (
            set(item["scores"]) != set(report["conditions"]["metrics"])
            or not all(_finite(value) for value in item["scores"].values())
        ):
            raise ValueError("Invalid scores")
    # Legacy reports retain their original completeness semantics. New reports
    # bind failure scores to the evaluation identity and mark each score source.
    failure_scores = conditions.get("failure_scores")
    if failure_scores is not None:
        if set(failure_scores) != set(conditions["metrics"]) or not all(
            _finite(v) for v in failure_scores.values()
        ):
            raise ValueError("Invalid failure scoring rule")
        for item in report["items"]:
            expected_source = "graded" if item["status"] == "graded" else "failure"
            if set(item.get("scores", {})) != set(failure_scores) or not all(
                _finite(v) for v in item["scores"].values()
            ):
                raise ValueError("Invalid item scores")
            if item.get("score_source") != expected_source:
                raise ValueError("Invalid score source")
            if expected_source == "failure" and item.get("scores") != failure_scores:
                raise ValueError("Missing or inconsistent failure scores")
        if type(report.get("failure_scored")) is not int or report["failure_scored"] != sum(
            i["status"] != "graded" for i in report["items"]
        ):
            raise ValueError("Invalid failure score count")
        if report["missing_policy"] != "failure_score":
            raise ValueError("Failure scoring requires the full planned denominator")
    if type(conditions.get("require_all_graded", False)) is not bool:
        raise ValueError("Invalid required execution policy")
    if type(conditions.get("require_all_attempted", False)) is not bool:
        raise ValueError("Invalid attempted execution policy")
    complete = (
        bool(expected)
        and (failure_scores is not None or all(i["status"] == "graded" for i in report["items"]))
        and (
            not conditions.get("require_all_graded", False)
            or all(i["status"] == "graded" for i in report["items"])
        )
        and (
            not conditions.get("require_all_attempted", False)
            or all(i["status"] in ("graded", "error") for i in report["items"])
        )
    )
    if type(report["complete"]) is not bool or report["complete"] != complete:
        raise ValueError("Invalid completeness claim")

    counts = {
        status: sum(i["status"] == status for i in report["items"])
        for status in ("graded", "error", "cancelled", "not_started")
    }
    for key, count in dict(
        planned=len(expected),
        valid=counts["graded"],
        errors=counts["error"],
        cancelled=counts["cancelled"],
        not_started=counts["not_started"],
    ).items():
        if type(report[key]) is not int or report[key] != count:
            raise ValueError("Invalid report counts")
    coverage = counts["graded"] / len(expected) if expected else 0
    if not _finite(report["coverage"]) or report["coverage"] != coverage:
        raise ValueError("Invalid coverage")
    if report["missing_policy"] not in ("unscored", "failure_score"):
        raise ValueError("Invalid missing score policy")
    denominator = counts["graded"] if report["missing_policy"] == "unscored" else len(expected)
    if report["denominator"] != denominator:
        raise ValueError("Invalid statistical denominator")
    if denominator and (
        set(report["metrics"]) != set(conditions["metrics"])
        or not all(_finite(v) for v in report["metrics"].values())
    ):
        raise ValueError("Invalid aggregate metrics")


def validate_comparable(candidate: dict, parent: dict) -> None:
    for report in (candidate, parent):
        validate_report(report)
        if report["split"] != "val" or not report["complete"]:
            raise ValueError("Gate requires complete Validation results")
    if candidate["conditions"] != parent["conditions"]:
        raise ValueError("Incomparable evaluation conditions")
