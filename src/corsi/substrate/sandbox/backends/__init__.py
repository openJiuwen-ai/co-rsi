# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Sandbox backend protocol exports and fail-closed backend resolver."""

from __future__ import annotations

import sys

from .protocol import (
    ISOLATION_RANK,
    BackendCapabilities,
    ExecResult,
    ExecutionRecord,
    ExecutionRole,
    ExecutionState,
    IsolationLevel,
    NetworkMode,
    SandboxBackend,
    SandboxSpec,
    SandboxUnavailableError,
    cpu_quota_env,
    sanitize_copy_out_tar,
)

__all__ = [
    "ISOLATION_RANK",
    "BackendCapabilities",
    "ExecResult",
    "ExecutionRecord",
    "ExecutionRole",
    "ExecutionState",
    "IsolationLevel",
    "NetworkMode",
    "SandboxBackend",
    "SandboxSpec",
    "SandboxUnavailableError",
    "cpu_quota_env",
    "resolve_backend",
    "sanitize_copy_out_tar",
]


def resolve_backend(
    isolation_level: IsolationLevel,
    *,
    platform: str | None = None,
    engine=None,
) -> SandboxBackend:
    """Resolve an explicit SandboxBackend without silent downgrade across platforms or levels."""
    target_platform = sys.platform if platform is None else platform
    if target_platform == "win32":
        raise SandboxUnavailableError("Pure native Windows is unsupported; use WSL2 + Docker")

    if isolation_level == "os_light":
        if target_platform.startswith("linux"):
            from .bwrap_linux import BwrapLinuxBackend

            return BwrapLinuxBackend()
        if target_platform == "darwin":
            from .seatbelt_darwin import SeatbeltDarwinBackend

            return SeatbeltDarwinBackend()
        raise SandboxUnavailableError(f"os_light backend unavailable on platform {target_platform!r}")

    if isolation_level in ("runc", "runsc"):
        from .docker_backend import DockerSandboxBackend

        return DockerSandboxBackend(engine=engine)

    raise SandboxUnavailableError(
        f"Isolation level {isolation_level!r} requires an external optional plugin and has no implicit fallback"
    )
