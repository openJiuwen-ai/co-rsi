# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""V1 SandboxBackend protocol, ExecutionRecord state machine, and copy-out sanitizer."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Literal, Protocol

from corsi.substrate.sandbox.client import SandboxError
from corsi.substrate.sandbox.payload import sanitize_copy_out_tar as sanitize_copy_out_tar

IsolationLevel = Literal["os_light", "runc", "runsc", "microvm"]
NetworkMode = Literal["no-network", "egress-gateway"]
ExecutionRole = Literal["candidate", "verifier", "oracle"]

ISOLATION_RANK: dict[str, int] = {
    "os_light": 1,
    "runc": 2,
    "runsc": 3,
    "microvm": 4,
}


class SandboxUnavailableError(SandboxError):
    """Raised when the requested isolation backend or runtime is unavailable; fallback is forbidden."""


class ExecutionState(StrEnum):
    """Lifecycle states of a managed sandbox execution."""

    PREFLIGHT_CHECKING = "PREFLIGHT_CHECKING"
    FAILED_PREFLIGHT = "FAILED_PREFLIGHT"
    PENDING_CREATE = "PENDING_CREATE"
    CANCELLED_TOMBSTONE = "CANCELLED_TOMBSTONE"
    RUNNING = "RUNNING"
    COLLECTING_ARTIFACTS = "COLLECTING_ARTIFACTS"
    DESTROYING = "DESTROYING"
    CLEANUP_CONFIRMED = "CLEANUP_CONFIRMED"


_VALID_TRANSITIONS: dict[ExecutionState, frozenset[ExecutionState]] = {
    ExecutionState.PREFLIGHT_CHECKING: frozenset({ExecutionState.FAILED_PREFLIGHT, ExecutionState.PENDING_CREATE}),
    ExecutionState.FAILED_PREFLIGHT: frozenset(),
    ExecutionState.PENDING_CREATE: frozenset(
        {ExecutionState.CANCELLED_TOMBSTONE, ExecutionState.RUNNING, ExecutionState.DESTROYING}
    ),
    ExecutionState.CANCELLED_TOMBSTONE: frozenset(),
    ExecutionState.RUNNING: frozenset({ExecutionState.COLLECTING_ARTIFACTS, ExecutionState.DESTROYING}),
    ExecutionState.COLLECTING_ARTIFACTS: frozenset({ExecutionState.DESTROYING}),
    ExecutionState.DESTROYING: frozenset({ExecutionState.CLEANUP_CONFIRMED}),
    ExecutionState.CLEANUP_CONFIRMED: frozenset(),
}


@dataclass
class ExecutionRecord:
    """Persistent execution ledger record supporting V1 state transitions and future slots."""

    run_id: str
    execution_id: str
    role: ExecutionRole
    request_digest: str
    deadline_at: float
    cleanup_confirmed: bool = False
    state: ExecutionState = ExecutionState.PREFLIGHT_CHECKING
    backend_type: str = ""
    isolation_level: IsolationLevel = "runc"
    handle_id: str | None = None
    remote_instance_id: str | None = None
    idempotency_key: str | None = None
    run_scope: str | None = None

    def transition_to(self, new_state: ExecutionState) -> None:
        """Advance state along allowed transitions; raise ValueError on illegal jumps."""
        allowed = _VALID_TRANSITIONS[self.state]
        if new_state not in allowed:
            raise ValueError(f"Illegal ExecutionState transition: {self.state.value} -> {new_state.value}")
        self.state = new_state
        if new_state == ExecutionState.CLEANUP_CONFIRMED:
            self.cleanup_confirmed = True

    def to_dict(self) -> dict[str, object]:
        """Serialize execution record fields cleanly for persistence or view projection."""
        return {
            "run_id": self.run_id,
            "execution_id": self.execution_id,
            "role": self.role,
            "request_digest": self.request_digest,
            "deadline_at": self.deadline_at,
            "cleanup_confirmed": self.cleanup_confirmed,
            "state": self.state.value,
            "backend_type": self.backend_type,
            "isolation_level": self.isolation_level,
            "handle_id": self.handle_id,
            "remote_instance_id": self.remote_instance_id,
            "idempotency_key": self.idempotency_key,
            "run_scope": self.run_scope,
        }


@dataclass(frozen=True)
class BackendCapabilities:
    """Static and probed capability descriptor advertised by a SandboxBackend."""

    backend_type: str
    isolation_level: IsolationLevel
    supports_offline_nic_removal: bool
    supports_cgroup_v2_memory_current: bool
    supports_snapshot_resume: bool
    supports_enforced_egress_gateway: bool = False


@dataclass(frozen=True)
class SandboxSpec:
    """Immutable specification required to instantiate an isolated sandbox."""

    run_id: str
    execution_id: str
    role: ExecutionRole
    isolation_level: IsolationLevel
    network_mode: NetworkMode
    cpu_quota_cores: int
    memory_limit_bytes: int
    pids_limit: int = 512
    allowed_domains: Sequence[str] = ()
    env_whitelist: Mapping[str, str] = field(default_factory=dict)
    denied_paths: Sequence[str] = ()
    proxy_port: int | None = None


@dataclass(frozen=True)
class ExecResult:
    """Normalized execution output from any SandboxBackend or TerminalSession."""

    command_id: str
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: int
    peak_memory_bytes: int | None
    timed_out: bool


class SandboxBackend(Protocol):
    """Unified async sandbox backend protocol shared by os_light, container, and optional slots."""

    async def preflight(self, required_level: IsolationLevel) -> None:
        """Run lightweight static checks plus a minimal verify_exec probe; raise SandboxUnavailableError."""

    def resource_capabilities(self) -> BackendCapabilities:
        ...

    async def create(self, spec: SandboxSpec) -> str:
        ...

    async def copy_in(self, handle_id: str, tar_stream: bytes, dest_dir: str) -> None:
        ...

    async def exec(
        self,
        handle_id: str,
        argv: Sequence[str],
        *,
        command_id: str,
        timeout_sec: float,
        no_change_timeout_sec: float | None = None,
    ) -> ExecResult:
        ...

    async def copy_out(self, handle_id: str, paths: Sequence[str]) -> tuple[bytes, dict]:
        """Return sanitized tar bytes and file digest metadata."""

    async def destroy(self, handle_id: str) -> bool:
        """Destroy sandbox resources and confirm absence before returning True."""


def cpu_quota_env(cpu_quota_cores: int) -> dict[str, str]:
    """Align build/runtime concurrency env vars with the assigned CPU quota to prevent false OOM."""
    if type(cpu_quota_cores) is not int or cpu_quota_cores < 1:
        raise ValueError(f"cpu_quota_cores must be a positive integer, got {cpu_quota_cores!r}")
    cores = str(cpu_quota_cores)
    return {
        "GOMAXPROCS": cores,
        "MAKEFLAGS": f"-j{cores}",
        "CMAKE_BUILD_PARALLEL_LEVEL": cores,
        "RAYON_NUM_THREADS": cores,
        "OMP_NUM_THREADS": cores,
        "UV_CONCURRENCY": cores,
        "OPENBLAS_NUM_THREADS": cores,
        "MKL_NUM_THREADS": cores,
    }
