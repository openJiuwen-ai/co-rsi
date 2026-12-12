# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared execution entry; process is trusted execution, not a security boundary."""

import asyncio
import base64
import math
import time
import uuid

from .backends import SandboxSpec, SandboxUnavailableError, resolve_backend
from .client import BrokerClient as BrokerClient
from .client import SandboxError as SandboxError
from .payload import decode_files, extract_tar_to_bytes_map, pack_relative_tar, relative_path


def _enforce_policy_guard(policy_guard, request):
    if policy_guard is None:
        return
    from corsi.substrate.storage.policy_guard import PolicyDecision, ToolInvocation

    invocation = ToolInvocation(
        tool_name="sandbox_exec",
        command=request["argv"],
        target_paths=tuple(request.get("result_paths", ())),
    )
    if policy_guard.evaluate(invocation) == PolicyDecision.DENY:
        raise PermissionError("Blocked by PolicyGuard")


def _validate_local_request(request):
    if any(not isinstance(request.get(key), str) or not request[key] for key in ("run_id", "task_id")):
        raise ValueError("Sandbox run and task identities are required")
    error = "Invalid process sandbox request"
    execution_id = request.get("execution_id")
    if not isinstance(execution_id, str) or not execution_id:
        raise ValueError(error)
    deadline = request.get("deadline")
    if type(deadline) not in (int, float) or not math.isfinite(deadline):
        raise ValueError(error)
    argv = request.get("argv")
    if not isinstance(argv, list) or not argv:
        raise ValueError(error)
    if any(not isinstance(value, str) or "\x00" in value for value in argv):
        raise ValueError(error)
    decoded_files = decode_files(request["files"])
    if not isinstance(request["result_paths"], list):
        raise ValueError("Invalid sandbox result paths")
    for path in request["result_paths"]:
        relative_path(path)
    return decoded_files


async def _execute_restricted(request, decoded_files, backend, cancelled):
    await backend.preflight("os_light")
    if cancelled():
        raise TimeoutError("Sandbox execution cancelled before creation")
    timeout_sec = max(0.05, float(request["deadline"]) - time.time())
    network_mode = request.get("network_mode", "no-network")
    if network_mode != "no-network":
        raise SandboxUnavailableError("restricted profile only permits no-network offline isolation")
    from corsi.substrate.storage.policy_guard import ExecEnvPolicy

    raw_env = dict(request.get("env_whitelist") or {})
    sanitized_env = ExecEnvPolicy.sanitize_env(
        raw_env,
        extra_allowlist=tuple(raw_env.keys()),
    )
    spec = SandboxSpec(
        run_id=request["run_id"],
        execution_id=request["execution_id"],
        role=request.get("role", "candidate"),
        isolation_level="os_light",
        network_mode="no-network",
        cpu_quota_cores=int(request.get("cpu_quota_cores", 1)),
        memory_limit_bytes=int(request.get("memory_limit_bytes", 512 * 1024 * 1024)),
        env_whitelist=sanitized_env,
        denied_paths=tuple(request.get("denied_paths", ())),
    )
    handle_id = await backend.create(spec)
    cleanup_confirmed = False
    try:
        if decoded_files:
            await backend.copy_in(handle_id, pack_relative_tar(decoded_files), ".")
        command_id = request.get("command_id") or uuid.uuid4().hex
        exec_res = await backend.exec(
            handle_id,
            request["argv"],
            command_id=command_id,
            timeout_sec=timeout_sec,
        )
        clean_tar, _ = await backend.copy_out(handle_id, request["result_paths"])
    finally:
        cleanup_confirmed = await backend.destroy(handle_id)

    return {
        "status": "timeout" if exec_res.timed_out else "completed",
        "cleanup_confirmed": cleanup_confirmed,
        "backend_type": backend.resource_capabilities().backend_type,
        "isolation_level": "os_light",
        "command_id": exec_res.command_id,
        "result": {
            "exit_code": exec_res.exit_code,
            "stdout": base64.b64encode(exec_res.stdout.encode("utf-8")).decode("ascii"),
            "stderr": base64.b64encode(exec_res.stderr.encode("utf-8")).decode("ascii"),
            "files": {
                name: base64.b64encode(data).decode("ascii")
                for name, data in extract_tar_to_bytes_map(clean_tar).items()
            },
            "timed_out": exec_res.timed_out,
            "duration_ms": exec_res.duration_ms,
        },
    }


def execute(request, *, directory=None, client=None, cancelled=lambda: False, policy_guard=None):
    """Dispatch one fixed-deadline execution without implicit profile fallback."""
    profile = request.get("profile")
    if profile == "restricted":
        decoded_files = _validate_local_request(request)
        _enforce_policy_guard(policy_guard, request)
        if time.time() >= request["deadline"]:
            raise TimeoutError("Sandbox deadline reached before execution")
        backend = resolve_backend("os_light", platform=request.get("platform"))
        return asyncio.run(_execute_restricted(request, decoded_files, backend, cancelled))
    if profile == "container":
        if client is None:
            from .client import client_from_environment

            client = client_from_environment()
        return client.execute(request, cancelled=cancelled)
    if profile != "process" or directory is None:
        raise ValueError("Process sandbox requires an explicit evidence directory")
    _validate_local_request(request)
    _enforce_policy_guard(policy_guard, request)
    from .process import execute as process_execute

    return process_execute(request, directory, cancelled)
