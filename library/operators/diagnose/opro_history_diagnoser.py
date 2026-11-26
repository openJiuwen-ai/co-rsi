# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""OPRO-inspired diagnosis stage, not a full search algorithm."""

import json
import math
from dataclasses import replace

from corsi.substrate.configuration import ConfigurationError, fields, integer
from library.operators.diagnose._method import MethodDiagnoser
from library.operators.diagnose.component_rca import _train
from library.operators._shared.evidence import bounded_evidence


class OPROHistoryDiagnoser(MethodDiagnoser):
    implementation_dependencies = (_train, bounded_evidence)
    train_only_context = True
    comparable_train_history = True

    object_kind = "instruction"

    history_required = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        result = fields(
            config,
            dict(
                history_enabled=True,
                history_max_queries=8,
                history_max_chars=12000,
                history_scope="all",
                history_limit=20,
                score_threshold=0.1,
                few_shot_size=3,
                max_evidence_chars=24000,
                seed=42,
            ),
            ("components", "optimization_object"),
        )
        cls(**result)
        return result

    def __init__(
        self,
        components,
        optimization_object,
        history_enabled=True,
        history_max_queries=8,
        history_max_chars=12000,
        history_scope="all",
        history_limit=20,
        score_threshold=0.1,
        few_shot_size=3,
        max_evidence_chars=24000,
        seed=42,
    ):
        super().__init__(
            components, optimization_object, history_enabled, history_max_queries, history_max_chars
        )
        if history_scope not in ("all", "ancestors", "successful", "parent_and_siblings"):
            raise ConfigurationError("history_scope", "Unknown candidate scope")
        integer(history_limit, "history_limit", 1)
        self.history_scope, self.history_limit = history_scope, history_limit
        if type(score_threshold) not in (int, float) or not math.isfinite(score_threshold):
            raise ConfigurationError("score_threshold", "Expected a finite score")
        integer(few_shot_size, "few_shot_size", 1)
        integer(max_evidence_chars, "max_evidence_chars", 1)
        integer(seed, "seed")
        self.score_threshold, self.few_shot_size = score_threshold, few_shot_size
        self.max_evidence_chars, self.seed = max_evidence_chars, seed

    def prepare_input(self, parent, rollout, ctx):
        data = super().prepare_input(parent, rollout, ctx)
        projected = _train(rollout, self.max_evidence_chars)
        projected['evaluation_id'] = rollout['evaluation_id']
        data['rollout'] = projected
        if ctx.history is None:
            raise ValueError("OPRO requires candidate history queries")
        request = dict(
            kind="proposals",
            paths=self.optimization_object["paths"],
            compare_to=rollout["evaluation_id"],
            scope=self.history_scope,
            anchor=parent.snapshot_id,
            count=self.history_limit,
            min_score=self.score_threshold,
            display_order="ascending",
            few_shot_size=self.few_shot_size,
            max_evidence_chars=self.max_evidence_chars,
            seed=self.seed + ctx.config.get("step", 0),
        )
        row = dict(request=request, response=ctx.history.query(request))
        if ctx.record is not None:
            ctx.record("diagnosis-history-initial", row)
        data["history_results"] = [row]
        return data

    def finalize(self, result, data):
        # Preserve the actual scored trajectory for Optimize, not merely the
        # diagnostic model's lossy paraphrase. No frozen schema is added.
        return replace(
            result,
            summary=json.dumps(
                dict(analysis=result.summary, history_results=data["history_results"]),
                ensure_ascii=False,
            ),
        )

    method_instructions = """[OPRO: diagnose]
Use read-only history queries to discover earlier instructions and their public Train results.
history_results initially contains threshold-filtered top comparable scored proposals,
displayed in ascending raw-score order, plus sampled task/output/metric evidence from
the unfiltered Train leader. The threshold only changes displayed history, not eligibility.
Use their actual file contents and scores as the optimization trajectory. If the response
is paginated, query the remaining pages before treating the history as complete.
Compare results only when task sets, metric names/directions and evaluation conditions are
compatible. Preserve raw scores and maximize/minimize direction; never assume a 0-100 scale.
Relate visible instruction differences to outcomes without claiming causality from scores alone.
Validation summaries or acceptance status alone cannot substitute for paired public Train evidence.
Summarize known proposals and reusable improvements in findings for optimization_object paths.
If history is absent, incomparable, truncated or budget-limited, state that explicitly in
insufficient_evidence and use current public feedback conservatively. Never fabricate a ranking."""
