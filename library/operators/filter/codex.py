# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Validate Codex configuration and syntax without running candidate code."""

from corsi.agents.codex import validate_config, validate_layout
from corsi.contracts.models import Decision
from library.operators.filter.resource_guard import ResourceGuard


class CodexGuard(ResourceGuard):
    def check(self, parent, candidate, diff, rollout, ctx):
        verdict = super().check(parent, candidate, diff, rollout, ctx)
        if not verdict.accepted:
            return verdict
        try:
            validate_layout(candidate.files)
            if "config.toml" in candidate.files:
                validate_config(candidate.files["config.toml"].decode("utf-8"))
        except (ValueError, UnicodeError) as error:
            return Decision(False, str(error))
        return verdict
