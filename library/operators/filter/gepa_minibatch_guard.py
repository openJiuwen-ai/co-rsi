# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""GEPA screening reuses the parent's reflection rollout and common report checks."""

import json

from corsi.substrate.configuration import fields
from library.operators.filter.candidate_dedup import CandidateDedupFilter
from library.operators.filter.novelty_and_minibatch_guard import NoveltyAndMinibatchGuard


class GEPAMinibatchGuard(NoveltyAndMinibatchGuard):
    comparison_inputs = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    def __init__(self):
        super().__init__(similarity_threshold=1, sample_size=3, min_gain=0, syntax_check=False)

    def _accept_improvement(self, improvement, ctx):
        criterion = json.loads(ctx.config["population"])["acceptance_criterion"]
        return improvement > 0 if criterion == "strict_improvement" else improvement >= 0

    def check(self, parent, candidate, diff, rollout, ctx):
        decision = CandidateDedupFilter().check(parent, candidate, diff, rollout, ctx)
        if not decision.accepted:
            return decision
        if ctx.probe is None:
            raise ValueError("GEPA requires managed TrainProbe")
        batch = tuple(sorted(task[0] for task in rollout["conditions"]["tasks"]))
        reports = [rollout, ctx.probe.run(candidate.snapshot_id, batch)]
        return self._compare_reports(parent, candidate, reports, batch, ctx)
