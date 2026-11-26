# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Reject candidates whose final optimization values already occur in a reference."""

from corsi.contracts.interfaces import FilterOperator
from corsi.contracts.models import Decision
from corsi.substrate.configuration import fields


class CandidateDedupFilter(FilterOperator):
    retry_safe = True
    comparison_inputs = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    def check(self, parent, candidate, diff, rollout, ctx):
        values = ctx.inputs["candidate_values"]
        duplicate = any(values == reference for reference in ctx.inputs["reference_values"])
        return Decision(
            not duplicate, "duplicate_instruction" if duplicate else "Unique candidate values"
        )
