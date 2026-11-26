# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Task-owned original paper L1/L2 admission rules."""

import json
import math

from corsi.adapters.benchmarks.paper.judge.decision import REQUIRED_SCORES, decide
from corsi.contracts.models import Decision
from corsi.contracts.validation import OperatorConfigurationError


def admit(candidate_val, parent_val, *, pairwise, ctx, l1_min_delta=0.0, accept_tie=False):
    if not all(
        r["split"] in ("val", "gate") and r["complete"] for r in (candidate_val, parent_val)
    ):
        raise OperatorConfigurationError("Gate requires complete formal summaries")
    child, parent = candidate_val["metrics"], parent_val["metrics"]
    for scores in (child, parent):
        if any(
            type(scores.get(k)) not in (int, float) or not math.isfinite(scores[k])
            for k in REQUIRED_SCORES
        ):
            raise OperatorConfigurationError(
                f"Gate metrics must contain finite {list(REQUIRED_SCORES)}"
            )
    if not isinstance(pairwise, dict):
        raise OperatorConfigurationError("Pairwise report must be a mapping")
    try:
        accepted, reason = decide(
            child,
            parent,
            pairwise_outcome=pairwise.get("outcome"),
            l1_min_delta=l1_min_delta,
            accept_tie=accept_tie,
        )
    except ValueError as exc:
        raise OperatorConfigurationError(str(exc)) from exc
    facts = dict(
        parent=parent["l1_composite"],
        candidate=child["l1_composite"],
        l2=pairwise["outcome"],
        l1_min_delta=l1_min_delta,
    )
    return Decision(accepted, f"{reason};{json.dumps(facts, sort_keys=True)}")
