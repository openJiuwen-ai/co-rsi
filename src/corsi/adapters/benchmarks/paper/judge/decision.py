# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Pure Gate rules for PaperPairedGate (design §4.3, §6). No model calls, no I/O.

Inputs are the numeric L1 gate scores the benchmark writes (``l1_composite``, ``l1_valid``,
``l1_dispersion_flag``) for candidate and parent, plus the L2 outcome of the candidate-vs-parent
comparison. Output is ``(accepted, reason)``; abstain is ``accepted=False`` with an ``abstain:`` prefix.
"""

from .pairwise import OUTCOMES

REQUIRED_SCORES = ("l1_composite", "l1_valid", "l1_dispersion_flag")
L2_SUFFIX = ";l2_reference=parent"
# Not an L2 outcome: the comparison was not run because L1 alone already decides the Gate.
SKIPPED = "skipped"


def l1_verdict(candidate: dict, parent: dict, *, l1_min_delta: float = 0.0):
    """Rules 2-4 (L1 only). Returns the rejection reason, or None when L2 must decide."""
    if l1_min_delta < 0:
        raise ValueError("l1_min_delta must be >= 0")
    for name, s in (("candidate", candidate), ("parent", parent)):
        missing = [k for k in REQUIRED_SCORES if k not in s]
        if missing:
            raise ValueError(f"{name} gate scores missing {missing}")
    if not candidate["l1_valid"] or not parent["l1_valid"]:
        return "abstain:l1_invalid"
    if candidate["l1_dispersion_flag"]:
        return "reject:dispersion"
    # l1_min_delta == 0 is the strict "Composite > Parent" rule
    if candidate["l1_composite"] <= parent["l1_composite"] - l1_min_delta:
        return "reject:composite"
    return None


def decide(
    candidate: dict,
    parent: dict,
    *,
    pairwise_outcome: str,
    l1_min_delta: float = 0.0,
    accept_tie: bool = False,
):
    """candidate / parent: gate score dicts. pairwise_outcome: L2 outcome of candidate vs parent,
    or ``SKIPPED`` when the evaluator saw L1 already reject (then L1 must reject here too)."""
    if pairwise_outcome not in OUTCOMES and pairwise_outcome != SKIPPED:
        raise ValueError(f"Invalid pairwise outcome {pairwise_outcome!r}")
    rejected = l1_verdict(candidate, parent, l1_min_delta=l1_min_delta)
    if rejected:
        return False, rejected
    if pairwise_outcome == SKIPPED:
        # evaluator and Gate disagree on L1 (e.g. different l1_min_delta): never promote without L2
        return False, "abstain:l2_skipped" + L2_SUFFIX
    if pairwise_outcome == "candidate_win":
        return True, "accept" + L2_SUFFIX
    if pairwise_outcome == "tie":
        return (True, "accept:tie" + L2_SUFFIX) if accept_tie else (False, "reject:tie" + L2_SUFFIX)
    if pairwise_outcome in ("position_conflict", "invalid"):
        return False, f"abstain:{pairwise_outcome}" + L2_SUFFIX
    return False, "reject:parent_win" + L2_SUFFIX
