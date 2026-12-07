# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Opt-in native conversation Optimize, using the existing delivery supervisor."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from contextlib import nullcontext
from pathlib import Path

from corsi._legacy_bindings import SESSION_RELOCATION_DIGESTS
from corsi.adapters.workers.continuous_session import dispatch
from corsi.adapters.workers.continuous_session.container import (
    ContainerSession,
    validate_container_session,
)
from corsi.adapters.workers.continuous_session.drivers.registry import (
    driver_sources,
    resolve_driver,
)
from corsi.adapters.workers.continuous_session.manager import SessionManager, write_json
from corsi.contracts.models import validate_relative_path
from corsi.substrate.configuration import ConfigurationError, fields
from library.common.operators.optimize.agentic_mutator import AgenticMutator

DRIVER_PACKAGE = Path(dispatch.__file__).resolve().parent


def normalize_instruction_object(value):
    try:
        result = fields(value, {}, ("kind", "paths"))
    except ConfigurationError as error:
        raise ConfigurationError(
            ".".join(filter(None, ("optimization_object", error.path))), error.reason
        ) from error
    if result["kind"] != "instruction":
        raise ConfigurationError("optimization_object.kind", "Expected instruction")
    if not isinstance(result["paths"], list) or len(result["paths"]) != 1:
        raise ConfigurationError(
            "optimization_object.paths", "Expected exactly one instruction file"
        )
    try:
        validate_relative_path(result["paths"][0])
    except ValueError as error:
        raise ConfigurationError("optimization_object.paths", str(error)) from error
    return result


def implementation_digest(driver):
    files = [
        Path(__file__),
        *DRIVER_PACKAGE.glob("*.py"),
        *driver_sources(driver),
        *DRIVER_PACKAGE.joinpath("drivers").glob("*.py"),
    ]
    digest = hashlib.sha256()
    entries = []
    for path in set(files):
        label = (
            path.relative_to(DRIVER_PACKAGE) if path.is_relative_to(DRIVER_PACKAGE) else path.name
        )
        entries.append((str(label), hashlib.sha256(path.read_bytes()).digest()))
    for label, content_sha256 in sorted(entries):
        digest.update(label.encode() + b"\0" + content_sha256)
    return digest.hexdigest()


def normalize_session(value, *, base_dir):
    required = {"directory", "scope_id", "backend", "model", "input_fingerprint", "driver"}
    allowed = required | {"history_policy", "adapter", "bundle_digest"}
    if not isinstance(value, dict) or set(value) - allowed or not required <= set(value):
        raise ValueError("Invalid session configuration fields")
    result = dict(value)
    if not isinstance(result["directory"], str) or not result["directory"].strip():
        raise ValueError("Session directory is required")
    root = Path(result["directory"])
    if not root.is_absolute():
        if base_dir is None:
            raise ValueError("Session directory must be absolute")
        root = Path(base_dir) / root
    if root.is_symlink():
        raise ValueError("Session directory must not be a symlink")
    result["directory"] = str(root.resolve())
    if not isinstance(result["scope_id"], str) or not re.fullmatch(
        r"[A-Za-z0-9_-]{16,128}", result["scope_id"]
    ):
        raise ValueError("A unique session scope is required")
    if not isinstance(result["model"], str) or not result["model"].strip():
        raise ValueError("A model identity is required")
    if not isinstance(result["input_fingerprint"], str) or not re.fullmatch(
        r"[0-9a-f]{64}", result["input_fingerprint"]
    ):
        raise ValueError("A frozen input fingerprint is required")
    driver, result["adapter"] = resolve_driver(result["backend"], result.get("adapter"))
    result["driver"] = driver.normalize_config(result["driver"])
    result.setdefault("history_policy", "best_effort")
    driver.capabilities.validate_policy(result["history_policy"])
    actual = implementation_digest(driver)
    frozen = result.get("bundle_digest")
    if frozen and frozen != actual:
        binding = result["adapter"]
        previous = SESSION_RELOCATION_DIGESTS.get((actual, binding["module"], binding["name"]), ())
        if frozen not in previous:
            raise ValueError("Session operator implementation changed; start a new run")
    result["bundle_digest"] = frozen or actual
    return result


class ContinuousSessionMutator(AgenticMutator):
    """Serialize native turns; parent selection and Scope import stay upstream."""

    retry_safe = False

    @staticmethod
    def configured_retry_safe(config):
        return config["sandbox"]["profile"] == "container"

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        config = dict(config)
        session = normalize_session(config.pop("session", None), base_dir=base_dir)
        obj = config.pop("optimization_object", None)
        obj = normalize_instruction_object(obj) if obj is not None else None
        agent = dict(
            backend="command",
            command=str(Path(sys.executable).absolute()),
            args=[
                str(DRIVER_PACKAGE / "dispatch.py"),
                "--workspace",
                "{workspace}",
                "--prompt-file",
                "{prompt_file}",
                "--state-dir",
                "{state_dir}",
            ],
            env=session["driver"].get("env_names", []),
            stdin=False,
        )
        if "agent" in config:
            incoming = AgenticMutator.normalize_config(
                {"agent": config["agent"]}, base_dir=base_dir
            )["agent"]
            expected = AgenticMutator.normalize_config({"agent": agent}, base_dir=base_dir)["agent"]
            if incoming != expected:
                raise ValueError("The continuous session driver cannot be bypassed")
        config["agent"] = agent
        sandbox = config.get("sandbox")
        if isinstance(sandbox, dict) and sandbox.get("profile") == "container":
            model = session["model"]
            if "gateway_ref" in sandbox and sandbox["gateway_ref"] != model:
                raise ValueError("sandbox.gateway_ref must match session.model")
            config["sandbox"] = dict(sandbox, gateway_ref=model)
        normalized = dict(
            AgenticMutator.normalize_config(config, base_dir=base_dir), session=session
        )
        if config.get("implementation_digest"):
            # normalize_config already verified the pinned Agentic transition.
            # Preserve the frozen value used by an existing native-session binding.
            normalized["implementation_digest"] = config["implementation_digest"]
        if obj is not None:
            normalized["optimization_object"] = obj
        if cls.configured_retry_safe(normalized):
            validate_container_session(normalized)
        return normalized

    def __init__(self, **config):
        normalized = self.normalize_config(config, base_dir=None)
        self.session = normalized.pop("session")
        self.optimization_object = normalized.pop("optimization_object", None)
        super().__init__(**normalized)
        self.config["implementation_digest"] = normalized["implementation_digest"]
        self._lease = None
        self._container = (
            ContainerSession(self.session, self.config)
            if self.configured_retry_safe(normalized)
            else None
        )

    def delivery_instructions(self, ctx):
        instructions = (
            "The current WORKSPACE contains the parent chosen by CO-RSI for this turn. "
            "Use these files as authoritative even when earlier conversation messages describe "
            "another version. Earlier candidates may have been rejected or rolled back. "
            "Preserve useful reasoning from the conversation; do not restore old source blindly. "
            f"This turn has a {self.config['timeout']}-second outer wall-clock limit, "
            "including API waits."
        )
        if self.optimization_object is not None:
            instructions += "\nOPTIMIZATION OBJECT: " + json.dumps(
                self.optimization_object, ensure_ascii=False
            )
        if "operation" in ctx.inputs and "reflection" in ctx.inputs:
            instructions += "\nACE PHASE: " + ctx.inputs["operation"]
            instructions += "\nACE REFLECTION: " + json.dumps(
                ctx.inputs["reflection"], ensure_ascii=False
            )
        return instructions

    def prepare_session(self, workspace, state, prompt_file, ctx):
        if self._lease is None:
            raise ValueError("Session lease was not established")
        if self._container is not None:
            self._container.prepare_session(self._lease, Path(state), ctx)
            return
        turn = dict(
            self._lease.turn,
            directory=self.session["directory"],
            model=self.session["model"],
            driver=self.session["driver"],
            adapter=self.session["adapter"],
            history_policy=self.session["history_policy"],
            max_product_bytes=self.config["max_product_bytes"],
        )
        write_json(Path(state) / "session-turn.json", turn)

    def execute_container(self, command, root, ctx):
        return self._container.execute(command, root, ctx)

    def prepare_delivery(self, candidate, before, after, state, log, ctx):
        if self._container is not None:
            self._container.prepare_delivery(self._lease, Path(state))
        receipt = self._lease.validate_delivery()
        if receipt.get("usage"):
            ctx.record("native-usage", receipt["usage"])
        continuity_keys = (
            "backend", "attempt_id", "sequence", "native_session_id", "resumed",
            "status", "safe_to_resume", "history_evidence", "lifecycle",
        )
        ctx.record("session-continuity", {key: receipt.get(key) for key in continuity_keys})
        return super().prepare_delivery(candidate, before, after, state, log, ctx)

    def optimize(self, candidate, diagnosis, ctx):
        binding_fields = dict(
            session={key: value for key, value in self.session.items() if key != "directory"},
            mutator=self.config,
        )
        if self.optimization_object is not None:
            binding_fields["optimization_object"] = self.optimization_object
        binding = hashlib.sha256(
            json.dumps(
                binding_fields, sort_keys=True, ensure_ascii=False, separators=(",", ":")
            ).encode()
        ).hexdigest()
        manager = SessionManager(
            self.session["directory"],
            scope_id=self.session["scope_id"],
            binding=binding,
            backend=self.session["backend"],
        )
        owner = self._container.ownership(ctx, binding) if self._container else nullcontext()
        # ACE can reuse a diagnosis after tally has moved the working parent.
        with (
            owner,
            manager.turn(attempt_id=ctx.call_id, parent_snapshot=candidate.parent_id) as lease,
        ):
            self._lease = lease
            try:
                return super().optimize(candidate, diagnosis, ctx)
            finally:
                self._lease = None
