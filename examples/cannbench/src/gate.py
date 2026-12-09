# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Task-owned official correctness and gain rules for the generic Gate."""
import json
import math

from corsi.contracts.models import Decision
from corsi.substrate.configuration import number


DEFAULT_MIN_RELATIVE_GAIN = 0.015


def admit(candidate_val, parent_val, *, pairwise, ctx, min_relative_gain=DEFAULT_MIN_RELATIVE_GAIN):
    number(min_relative_gain, "min_relative_gain", 0, inclusive=True)
    reports = (parent_val, candidate_val)
    if any(r["split"] != "val" or not r["complete"] or not r["items"] for r in reports):
        return Decision(False, "Incomplete official evaluation")
    if candidate_val["conditions"] != parent_val["conditions"]:
        raise ValueError("Incomparable official evaluation conditions")

    def valid(report):
        return all(item["status"] == "graded" and item["scores"]["correct"] == 1.0 for item in report["items"])

    if not valid(candidate_val):
        return Decision(False, "Candidate did not pass all official cases")
    parent, child = (r["metrics"]["score"] for r in reports)
    if not all(type(v) in (float, int) and math.isfinite(v) for v in (parent, child)):
        return Decision(False, "Missing official score")
    improvement = (child - parent) / max(abs(parent), 1e-12)
    accepted = (not valid(parent_val)) or (child > parent and improvement >= min_relative_gain)
    return Decision(accepted, json.dumps(dict(parent=parent, candidate=child,
        relative_gain=improvement, required_gain=min_relative_gain, accepted=accepted)))


def admit_exploration(candidate_val, parent_val, *, pairwise, ctx):
    """Retain correct branches for future exploration, including slower candidates."""
    if candidate_val["conditions"] != parent_val["conditions"]:
        raise ValueError("Incomparable official evaluation conditions")
    score = candidate_val["metrics"].get("score")
    passed = (candidate_val["split"] == "val" and candidate_val["complete"] and bool(candidate_val["items"])
        and type(score) in (int, float) and math.isfinite(score)
        and all(i["status"] == "graded" and i["scores"].get("correct") == 1.0 for i in candidate_val["items"]))
    reason = "Retain correct exploration branch" if passed else "Incomplete or incorrect official candidate"
    return Decision(bool(passed), reason)
