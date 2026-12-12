# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""S_05 JSON-interoperable reports shared by operators and substrate."""

from math import isfinite
from typing import NotRequired, TypedDict

from corsi.contracts.benchmark import GradingMetering, MetricDefinition, validate_metrics


class EvaluationConditions(TypedDict):
    tasks: list[list[str]]
    repetitions: int
    seed: int | None
    grader: str
    runtime: str
    primary_metric: str
    metrics: dict[str, MetricDefinition]
    grading_metering: GradingMetering
    execution_tokens_all_attempts: bool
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
    evidence_incomplete: NotRequired[bool]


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
    aggregator_snapshot_id: NotRequired[str]
    ensemble_members: NotRequired[list[dict]]
    judged_mean_score: NotRequired[float | None]
    no_verdict_count: NotRequired[int]
    guardrail_rejected_count: NotRequired[int]


def _is_bool(value):
    return value is True or value is False


def _finite(value):
    return type(value) in (int, float) and isfinite(value)


def validate_report(report: dict) -> None:
    """Validate identities and completeness independently of result order."""
    if report["split"] not in ("train", "val", "test") or not all(
        isinstance(report[key], str) and report[key].strip() for key in ("run_id", "evaluation_id", "snapshot_id")
    ):
        raise ValueError("Invalid evaluation identity")
    if "ensemble_members" in report:
        members = report["ensemble_members"]
        if not isinstance(members, list) or not members or any(
            not isinstance(member, dict)
            or not all(isinstance(member.get(key), str) and member[key].strip()
                       for key in ("snapshot_id", "evaluation_id"))
            for member in members
        ):
            raise ValueError("Invalid ensemble members")
    if "aggregator_snapshot_id" in report:
        aggregator = report["aggregator_snapshot_id"]
        if not isinstance(aggregator, str) or not aggregator.strip() or aggregator != report["snapshot_id"]:
            raise ValueError("Invalid aggregator snapshot identity")
    conditions = report["conditions"]
    tasks = conditions["tasks"]
    invalid_conditions = "Invalid evaluation conditions"
    repetitions = conditions["repetitions"]
    if type(repetitions) is not int or repetitions < 1:
        raise ValueError(invalid_conditions)
    if len({t[0] for t in tasks}) != len(tasks) or any(
        len(t) != 2 or not all(isinstance(v, str) and v for v in t) for t in tasks
    ):
        raise ValueError(invalid_conditions)
    validate_metrics(conditions["metrics"])
    if conditions.get("primary_metric") not in conditions["metrics"]:
        raise ValueError("Evaluation primary metric is not declared by Benchmark")
    metering = conditions.get("grading_metering")
    if not isinstance(metering, dict) or metering.keys() != {"mode", "no_model"}:
        raise ValueError("Invalid evaluation grading metering")
    if metering["mode"] not in ("none", "gateway", "external") or not _is_bool(metering["no_model"]):
        raise ValueError("Invalid evaluation grading metering")
    if metering["mode"] != "none" and metering["no_model"]:
        raise ValueError("Invalid evaluation grading metering")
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
    failure_scores = conditions["failure_scores"]
    expected_failures = {name: metric["failure_score"] for name, metric in conditions["metrics"].items()}
    if failure_scores != expected_failures or not all(_finite(v) for v in failure_scores.values()):
        raise ValueError("Invalid failure scoring rule")
    for item in report["items"]:
        expected_source = "graded" if item["status"] == "graded" else "failure"
        if set(item.get("scores", {})) != set(failure_scores) or not all(_finite(v) for v in item["scores"].values()):
            raise ValueError("Invalid item scores")
        if item.get("score_source") != expected_source:
            raise ValueError("Invalid score source")
        if expected_source == "failure" and item["scores"] != failure_scores:
            raise ValueError("Missing or inconsistent failure scores")
    if type(report.get("failure_scored")) is not int or report["failure_scored"] != sum(
        i["status"] != "graded" for i in report["items"]
    ):
        raise ValueError("Invalid failure score count")
    if report["missing_policy"] != "failure_score":
        raise ValueError("Failure scoring requires the full planned denominator")
    if not isinstance(conditions.get("require_all_graded", False), bool):
        raise ValueError("Invalid required execution policy")
    if not isinstance(conditions.get("require_all_attempted", False), bool):
        raise ValueError("Invalid attempted execution policy")
    complete = (
        bool(expected)
        and not any(i.get("evidence_incomplete") for i in report["items"])
        and (not conditions.get("require_all_graded", False) or all(i["status"] == "graded" for i in report["items"]))
        and (
            not conditions.get("require_all_attempted", False)
            or all(i["status"] in ("graded", "error") for i in report["items"])
        )
    )
    if not isinstance(report["complete"], bool) or report["complete"] != complete:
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
    denominator = len(expected)
    if report["denominator"] != denominator:
        raise ValueError("Invalid statistical denominator")
    if denominator and (
        set(report["metrics"]) != set(conditions["metrics"]) or not all(_finite(v) for v in report["metrics"].values())
    ):
        raise ValueError("Invalid aggregate metrics")
    if "judged_mean_score" in report:
        judged_mean = report["judged_mean_score"]
        if judged_mean is not None and not _finite(judged_mean):
            raise ValueError("Invalid judged_mean_score")
    for count_key in ("no_verdict_count", "guardrail_rejected_count"):
        if count_key in report:
            count_val = report[count_key]
            if type(count_val) is not int or count_val < 0:
                raise ValueError(f"Invalid {count_key}")


def validate_comparable(candidate: dict, parent: dict) -> None:
    for report in (candidate, parent):
        validate_report(report)
        if report["split"] != "val" or not report["complete"]:
            raise ValueError("Gate requires complete Validation results")
    if candidate["conditions"] != parent["conditions"]:
        raise ValueError("Incomparable evaluation conditions")
