# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Validate native resources within the ordinary YAML-compiled Scope."""

import yaml

from corsi.agents.jiuwenswarm import validate_agent
from corsi.contracts.models import Decision
from library.operators.filter.declared_change_paths import DeclaredChangePathsFilter
from library.operators.filter.syntax_check import SyntaxCheck


class JiuwenResourceGuard(SyntaxCheck):

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        value = dict(config)
        ahe = value.pop("ahe", False)
        if type(ahe) is not bool:
            raise ValueError("ahe must be boolean")
        return dict(super().normalize_config(value, base_dir=base_dir), ahe=ahe)

    def __init__(self, *, ahe=False, **config):
        super().__init__(**config)
        self.ahe = ahe

    def check(self, parent, candidate, diff, rollout, ctx):
        result = super().check(parent, candidate, diff, rollout, ctx)
        if not result.accepted:
            return result
        try:
            if "agent.yaml" in candidate.files:
                agent = validate_agent(candidate.files["agent.yaml"])
                if (
                    set(agent["tools"]) - {"read_file"}
                    or agent["skills"]
                    and "read_file" not in agent["tools"]
                ):
                    raise ValueError(
                        "Native Skill selection requires the supported read_file capability"
                    )
            for path, content in candidate.files.items():
                if not path.startswith("skills/") or not path.endswith("/SKILL.md"):
                    continue
                parts = path.split("/")
                if len(parts) != 3:
                    raise ValueError("Native Skill entry must be skills/<name>/SKILL.md")
                raw = content.decode("utf-8").replace("\r\n", "\n")
                if not raw.startswith("---\n") or "\n---\n" not in raw[4:]:
                    raise ValueError("Missing Skill frontmatter")
                header, body = raw[4:].split("\n---\n", 1)
                metadata = yaml.safe_load(header)
                if (
                    not isinstance(metadata, dict)
                    or metadata.get("name") != parts[1]
                    or not isinstance(metadata.get("description"), str)
                    or not metadata["description"].strip()
                    or not body.strip()
                ):
                    raise ValueError("Invalid native Skill metadata or body")
        except (KeyError, TypeError, UnicodeError, ValueError, yaml.YAMLError) as error:
            return Decision(False, str(error))
        if self.ahe:
            return DeclaredChangePathsFilter().check(parent, candidate, diff, rollout, ctx)
        return Decision(True, "Native resource configuration and changed syntax valid")
