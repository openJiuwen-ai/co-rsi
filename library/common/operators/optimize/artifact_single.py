# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""One role's optimization; group scheduling, evaluation and promotion live upstream."""

import copy
import hashlib
from dataclasses import dataclass, replace
from pathlib import Path

from corsi.adapters.workers.agentic.cli import normalize_agent
from library.common.operators._artifact_task import (
    TaskAgentIsolation,
    check_readonly,
    files_of,
    roles,
)
from library.common.operators.optimize.artifact import ArtifactAgent, ArtifactPatch, _Proposal
from library.common.operators.optimize.continuous_session_mutator import ContinuousSessionMutator


@dataclass
class _RoleBinding:
    """Effective options exposed to the inherited Optimize implementation and its hooks."""

    objective: str | None = None
    config: dict | None = None
    session: dict | None = None


class _Role:
    def __init__(self, *args, **kwargs):
        self._binding = _RoleBinding()
        super().__init__(*args, **kwargs)

    def _bind_role(self, role, ctx):
        # Keep runtime hooks and resources on the shallow execution view. Only
        # the settings record belongs to this invocation.
        bound = copy.copy(self)
        bound.configure_role(role, ctx)
        return bound

    def configure_role(self, role, ctx):
        """Apply the effective settings to this invocation's execution view."""
        self._binding = self._role_binding(role, ctx)

    def optimize(self, candidate, diagnosis, ctx):
        check_readonly(candidate)
        name = ctx.config.get("agent_id")
        entries = roles(files_of(candidate), ctx.config.get("num_agents"), access=candidate.access)
        role = next((item for item in entries if item["id"] == name), None)
        if role is None:
            raise ValueError("A configured task agent_id is required")
        bound = self._bind_role(role, ctx)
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
    @property
    def objective(self):
        return self._binding.objective

    @objective.setter
    def objective(self, value):
        self._binding.objective = value

    def _role_binding(self, role, ctx):
        return replace(self._binding, objective=role["objective"])


class _AgentRole(_Role):
    @property
    def config(self):
        return self._binding.config

    @config.setter
    def config(self, value):
        self._binding.config = value

    def _role_binding(self, role, ctx):
        config = dict(self.config, objective=role["objective"])
        role_agents = getattr(self, "role_agents", None)
        if role_agents:
            name = role["id"]
            if name not in role_agents:
                raise ValueError("No Worker binding for task agent: " + name)
            config["agent"] = role_agents[name]
        return replace(self._binding, config=config)


class ArtifactSingleAgent(_AgentRole, ArtifactAgent):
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
        self.role_agents = {key: normalize_agent(agent) for key, agent in (role_agents or {}).items()}
        super().__init__(**config)


class ArtifactSingleSession(_AgentRole, TaskAgentIsolation, ContinuousSessionMutator):
    @property
    def session(self):
        return self._binding.session

    @session.setter
    def session(self, value):
        self._binding.session = value

    def _role_binding(self, role, ctx):
        binding = super()._role_binding(role, ctx)
        identity = hashlib.sha256((ctx.config["run_id"] + ":" + role["id"]).encode()).hexdigest()
        session = dict(
            self.session,
            directory=str(Path(self.session["directory"]) / identity),
            scope_id=hashlib.sha256((self.session["scope_id"] + identity).encode()).hexdigest(),
        )
        return replace(binding, session=session)

    def delivery_instructions(self, ctx):
        return super().delivery_instructions(ctx) + "\n" + self.task_instructions

    def optimize(self, candidate, diagnosis, ctx):
        bound = self.bind_task_instructions(files_of(candidate))
        return super(ArtifactSingleSession, bound).optimize(candidate, diagnosis, ctx)
