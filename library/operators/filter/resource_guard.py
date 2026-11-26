# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Validate resource configuration without importing candidate code."""

import yaml

from corsi.agents.components import validate_agent
from corsi.agents.miniagent.resources.runtime.workspace import RESERVED_RAILS, parse_role, selected_tools
from corsi.contracts.models import Decision
from library.operators.filter.syntax_check import SyntaxCheck


class ResourceGuard(SyntaxCheck):
    def check(self, parent, candidate, diff, rollout, ctx):
        verdict = super().check(parent, candidate, diff, rollout, ctx)
        if not verdict.accepted:
            return verdict
        try:
            selected = {}
            has_config = "agent.yaml" in candidate.files
            if has_config:
                selected = validate_agent(candidate.files["agent.yaml"])
                if RESERVED_RAILS.intersection(selected.get("rails", [])):
                    raise ValueError("Agent configuration cannot explicitly select built-in Rails")
            # The Guard receives a Scope view. A selected tool may be in a
            # fixed file that is visible only to full snapshot validation.
            paths = candidate.files.keys()
            if not has_config:
                paths = {row.path for row in diff} & paths
            selected_tools(candidate.files.__getitem__, paths, selected.get("tools", []), complete=False)
            for path, content in candidate.files.items():
                if path.startswith("sub_agents/") and path.endswith(".md"):
                    parse_role(content.decode("utf-8"), path.rsplit("/", 1)[-1][:-3])
        except (ValueError, TypeError, yaml.YAMLError) as error:
            return Decision(False, str(error))
        return Decision(True, "Resource configuration and changed Python syntax valid")
