# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Read task-owned knowledge from the visible snapshot, never from host paths."""

import copy
import json
import os
import re
import subprocess

from corsi.contracts.models import FileAccess, ScopeSpec, validate_relative_path
from corsi.substrate.storage.scope_guard import ScopeGuard

KNOWLEDGE = "context/KNOWLEDGE.md"
TASK = "context/task.json"
LIMIT = 65536


def matches(path, pattern):
    return ScopeGuard(ScopeSpec(editable_globs=(pattern,))).resolve(path) == FileAccess.EDITABLE


def context(files):
    def read_text(path):
        raw = files.get(path, b"")
        if len(raw) > LIMIT:
            raise ValueError(f"Task context exceeds {LIMIT} bytes: {path}")
        return raw.decode("utf-8")

    task_text = read_text(TASK)
    knowledge = read_text(KNOWLEDGE)
    task = json.loads(task_text) if task_text else {}
    if not isinstance(task, dict) or set(task) - {"objective", "agents", "mode", "num_agents"}:
        raise ValueError("Task context supports objective, agents, mode and num_agents")
    if task.get("mode", "joint") not in ("joint", "adversarial"):
        raise ValueError("Task mode must be joint or adversarial")
    if "objective" in task and (not isinstance(task["objective"], str) or not task["objective"].strip()):
        raise ValueError("Task objective must be nonempty text")
    return dict(task=task, knowledge=knowledge)


def objective_file(files, path):
    validate_relative_path(path)
    if not path.startswith("context/"):
        raise ValueError("Agent objective files must be under context/")
    if path not in files:
        raise ValueError(f"Agent objective file is missing or not visible: {path}")
    raw = files[path]
    if len(raw) > LIMIT:
        raise ValueError(f"Agent objective exceeds {LIMIT} bytes: {path}")
    value = raw.decode("utf-8").strip()
    if not value:
        raise ValueError(f"Agent objective file is empty: {path}")
    return value


def roles(files, num_agents=None, access=None):
    task = context(files)["task"]
    entries = task.get("agents")
    count = (
        num_agents
        if num_agents is not None
        else task.get("num_agents", len(entries) if isinstance(entries, list) else 0)
    )
    valid_count = type(count) is int and count >= 2
    if not valid_count or not isinstance(entries, list) or count != len(entries):
        raise ValueError("num_agents must match the number of defined task agents (at least two)")
    result, seen = [], set()
    for item in entries:
        if not isinstance(item, dict) or set(item) not in (
            {"id", "objective", "editable"},
            {"id", "objective_file", "editable"},
        ):
            raise ValueError("Each task agent needs id, editable and exactly one objective source")
        item = dict(item)
        name = item["id"]
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name) or name in seen:
            raise ValueError("Agent IDs must be unique portable names")
        seen.add(name)
        if "objective_file" in item:
            item["objective"] = objective_file(files, item["objective_file"])
            if access and access(item["objective_file"]) == "editable":
                raise ValueError("Agent objective files must be read-only")
        if not isinstance(item["objective"], str) or not item["objective"].strip():
            raise ValueError("Agent objectives must be nonempty")
        patterns = item["editable"]
        if (
            not isinstance(patterns, list)
            or not patterns
            or any(
                not isinstance(p, str) or not p or p.startswith("/") or ".." in p.split("/") or "\\" in p
                for p in patterns
            )
        ):
            raise ValueError("Each agent needs relative editable path rules")
        result.append(item)
    return result


def files_of(candidate):
    return {path: candidate.read_bytes(path) for path in candidate.list_paths()}


def instructions(files):
    return "TASK CONTEXT (task data; platform permissions still apply):\n" + json.dumps(
        context(files), ensure_ascii=False
    )


def check_readonly(candidate):
    for path in (TASK, KNOWLEDGE):
        if candidate.access(path) == "editable":
            raise ValueError(f"Task context must be read-only: {path}")


class TaskAgentIsolation:
    """Optional UID-isolated Worker protocol, independent of the task domain."""

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        value = dict(config)
        uid = value.pop("workspace_uid", None)
        if uid is not None and (type(uid) is not int or uid <= 0):
            raise ValueError("workspace_uid must be a positive integer")
        normalized = super().normalize_config(value, base_dir=base_dir)
        if uid is not None:
            if normalized.get("session"):
                raise ValueError("Continuous session does not support workspace_uid")
            normalized["workspace_uid"] = uid
        return normalized

    def __init__(self, workspace_uid=None, **config):
        super().__init__(**config)
        if workspace_uid is not None and self.config.get("session"):
            raise ValueError("Continuous session does not support workspace_uid")
        self.workspace_uid = workspace_uid
        self._task_instructions = ""

    def bind_task_instructions(self, files):
        """Attach snapshot instructions to a copy for this invocation."""
        bound = copy.copy(self)
        bound.set_task_instructions(files)
        return bound

    @property
    def task_instructions(self):
        return self._task_instructions

    def set_task_instructions(self, files):
        """Read the instructions for this execution view from its snapshot."""
        self._task_instructions = instructions(files)

    def prepare_session(self, workspace, state, prompt_file, ctx):
        if self.workspace_uid is None:
            super().prepare_session(workspace, state, prompt_file, ctx)
            return
        if os.name != "posix" or os.getuid() != 0:
            raise ValueError("UID-isolated worker requires a Linux root supervisor")
        super().prepare_session(workspace, state, prompt_file, ctx)
        probe = subprocess.run(
            [self.config["agent"]["command"], "--corsi-agent-probe"],
            capture_output=True,
            text=True,
            timeout=15,
            check=True,
        )
        identity = json.loads(probe.stdout)
        if (
            identity.get("uid") != self.workspace_uid
            or identity.get("grading_secret_present") is not False
            or identity.get("platform_env_readable") is not False
        ):
            raise ValueError("Worker UID/credential isolation probe failed")
        workspace.parent.chmod(0o711)
        for path in (workspace, *workspace.rglob("*"), state, *state.rglob("*")):
            if path.is_symlink():
                # Shared readonly files remain owned by the root supervisor.
                continue
            os.chown(path, self.workspace_uid, self.workspace_uid)
