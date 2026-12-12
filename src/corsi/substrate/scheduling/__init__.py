# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Substrate scheduling primitives: lifecycle state machine, dual clocks, retry policy, and config mapping."""

from __future__ import annotations

from .config_mapping import (
    PROFILES,
    ResolvedSchedulingConfig,
    detect_cgroup_resources,
    resolve_scheduling_config,
)
from .lifecycle import (
    TERMINAL_STAGES,
    ClockBudget,
    DualClock,
    ExecutionLifecycle,
    ExecutionStage,
    RunningSubstate,
    TeardownSubstate,
    WaitReason,
)
from .retry_policy import (
    DEFAULT_RETRY_EXCLUDE_KINDS,
    DEFAULT_RETRY_EXCLUDE_PHRASES,
    TRANSIENT_HTTP_CODES,
    CancelToken,
    DeterministicFailureError,
    InfeasibleRequestError,
    RetryDecision,
    RetryPolicy,
)

__all__ = [
    "CancelToken",
    "ClockBudget",
    "DEFAULT_RETRY_EXCLUDE_KINDS",
    "DEFAULT_RETRY_EXCLUDE_PHRASES",
    "DeterministicFailureError",
    "DualClock",
    "ExecutionLifecycle",
    "ExecutionStage",
    "InfeasibleRequestError",
    "PROFILES",
    "ResolvedSchedulingConfig",
    "RetryDecision",
    "RetryPolicy",
    "RunningSubstate",
    "TERMINAL_STAGES",
    "TRANSIENT_HTTP_CODES",
    "TeardownSubstate",
    "WaitReason",
    "detect_cgroup_resources",
    "resolve_scheduling_config",
]
