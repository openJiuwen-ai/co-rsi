# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Combine Harness resource and AHE manifest checks."""

from corsi.agents.components import validate_agent
from corsi.contracts.models import Decision, ScopeSpec
from corsi.substrate.storage.scope_guard import ScopeGuard
from library.operators.filter.declared_change_paths import DeclaredChangePathsFilter
from library.operators.filter.resource_guard import ResourceGuard
from library.operators.filter.syntax_check import SyntaxCheck


class HarnessGuard(ResourceGuard):

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        value = dict(config)
        editable = value.pop("editable_globs", [])
        ScopeGuard(ScopeSpec(editable))
        return dict(
            super().normalize_config(value, base_dir=base_dir), editable_globs=list(editable)
        )

    def __init__(self, editable_globs=(), **config):
        super().__init__(**config)
        self.editable = ScopeGuard(ScopeSpec(editable_globs))

    def check(self, parent, candidate, diff, rollout, ctx):
        result = super().check(parent, candidate, diff, rollout, ctx)
        if not result.accepted:
            return result
        if "agent.yaml" in parent.files and "agent.yaml" not in candidate.files:
            return Decision(False, "Agent resource configuration cannot be deleted")
        if "agent.yaml" in candidate.files:
            selections = validate_agent(candidate.files["agent.yaml"])
            prompts = dict(system="prompts/system.md")
            prompts.update(selections.get("prompts", {}))
            for path in prompts.values():
                # Hidden fixed files are not part of this Guardrail's view.
                # Declared editable prompt paths, including future paths, are.
                visible = (
                    path in parent.files
                    or path in candidate.files
                    or self.editable.resolve(path) == "editable"
                )
                if visible and not candidate.files.get(path):
                    return Decision(False, "Selected prompt missing or empty: " + path)
        return DeclaredChangePathsFilter().check(parent, candidate, diff, rollout, ctx)
