# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""PaperPairedGate (design §4.3, §6): L1 validity / dispersion / strict composite gain, then the L2 outcome.

The L2 outcome comes from the ``evaluation.pairwise`` port (``PaperPairwiseEvaluator``), which compares
the candidate with its parent; the kernel passes that report to ``decide_paired``. The rules themselves
live in ``judge.decision.decide``."""

import json
import math

from corsi.adapters.benchmarks.paper.judge.decision import REQUIRED_SCORES, decide
from corsi.contracts.interfaces import GateOperator
from corsi.contracts.models import Decision
from corsi.contracts.validation import OperatorConfigurationError


class PaperPairedGate(GateOperator):
    retry_safe = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        from corsi.substrate.configuration import fields

        result = fields(config, dict(l1_min_delta=0.0, accept_tie=False))
        cls(**result)
        return result

    def __init__(self, l1_min_delta=0.0, accept_tie=False):
        if (
            type(l1_min_delta) not in (int, float)
            or not math.isfinite(l1_min_delta)
            or l1_min_delta < 0
        ):
            raise OperatorConfigurationError("l1_min_delta must be a finite number >= 0")
        if type(accept_tie) is not bool:
            raise OperatorConfigurationError("accept_tie must be a boolean")
        self.l1_min_delta, self.accept_tie = float(l1_min_delta), accept_tie

    def decide(self, candidate_gate, parent_gate, ctx):
        raise OperatorConfigurationError(
            "PaperPairedGate requires evaluation.pairwise (PaperPairwiseEvaluator)"
        )

    def decide_paired(self, candidate_gate, parent_gate, pairwise, ctx):
        if not all(
            r["split"] in ("val", "gate") and r["complete"] for r in (candidate_gate, parent_gate)
        ):
            raise OperatorConfigurationError("Gate requires complete formal summaries")
        child, parent = candidate_gate["metrics"], parent_gate["metrics"]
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
                l1_min_delta=self.l1_min_delta,
                accept_tie=self.accept_tie,
            )
        except ValueError as exc:
            raise OperatorConfigurationError(str(exc)) from exc
        facts = dict(
            parent=parent["l1_composite"],
            candidate=child["l1_composite"],
            l2=pairwise["outcome"],
            l1_min_delta=self.l1_min_delta,
        )
        return Decision(accepted, f"{reason};{json.dumps(facts, sort_keys=True)}")
