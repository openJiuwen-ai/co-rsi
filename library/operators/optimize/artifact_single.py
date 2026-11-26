# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""One role's optimization; group scheduling, evaluation and promotion live upstream."""

import copy
import hashlib
from pathlib import Path

from corsi.adapters.workers.agentic.cli import normalize_agent
from library.operators._artifact_task import (
    TaskAgentIsolation,
    check_readonly,
    files_of,
    instructions,
    roles,
)
from library.operators.optimize.artifact import ArtifactAgent, ArtifactPatch, _Proposal
from library.operators.optimize.continuous_session_mutator import ContinuousSessionMutator


class _Role:
    def optimize(self, candidate, diagnosis, ctx):
        check_readonly(candidate)
        name = ctx.config.get("agent_id")
        entries = roles(files_of(candidate), ctx.config.get("num_agents"), access=candidate.access)
        role = next((item for item in entries if item["id"] == name), None)
        if role is None:
            raise ValueError("A configured task agent_id is required")
        bound = copy.copy(self)
        if isinstance(self, ArtifactPatch):
            bound.objective = role["objective"]
        else:
            bound.config = dict(self.config, objective=role["objective"])
            if getattr(self, "role_agents", None):
                if name not in self.role_agents:
                    raise ValueError("No Worker binding for task agent: " + name)
                bound.config["agent"] = self.role_agents[name]
        if hasattr(self, "session"):
            identity = hashlib.sha256((ctx.config["run_id"] + ":" + name).encode()).hexdigest()
            bound.session = dict(
                self.session,
                directory=str(Path(self.session["directory"]) / identity),
                scope_id=hashlib.sha256((self.session["scope_id"] + identity).encode()).hexdigest(),
            )
        scoped = _Proposal(candidate, files_of(candidate), role["editable"])
        super(_Role, bound).optimize(scoped, diagnosis, ctx)
        before = files_of(candidate)
        for path in sorted(before.keys() | scoped.files.keys()):
            if before.get(path) == scoped.files.get(path):
                continue
            if path in scoped.files:
                candidate.write_bytes(path, scoped.files[path])
            else:
                candidate.delete(path)


class ArtifactSinglePatch(_Role, ArtifactPatch):
    pass


class ArtifactSingleAgent(_Role, ArtifactAgent):
    """Task-role isolation with optional role-specific Worker command bindings."""

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        value = dict(config)
        agents = value.pop("role_agents", {})
        if not isinstance(agents, dict) or any(not isinstance(k, str) or not k for k in agents):
            raise ValueError("role_agents must map task agent IDs to Worker commands")
        result = super().normalize_config(value, base_dir=base_dir)
        if agents:
            result["role_agents"] = {key: normalize_agent(agent) for key, agent in agents.items()}
        return result

    def __init__(self, role_agents=None, **config):
        self.role_agents = {
            key: normalize_agent(agent) for key, agent in (role_agents or {}).items()
        }
        super().__init__(**config)


class ArtifactSingleSession(_Role, TaskAgentIsolation, ContinuousSessionMutator):
    def delivery_instructions(self, ctx):
        return super().delivery_instructions(ctx) + "\n" + self._task_instructions

    def optimize(self, candidate, diagnosis, ctx):
        bound = copy.copy(self)
        bound._task_instructions = instructions(files_of(candidate))
        return super(ArtifactSingleSession, bound).optimize(candidate, diagnosis, ctx)
