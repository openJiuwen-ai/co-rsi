# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Re-export lifecycle state machine and dual-clock primitives from substrate."""

from corsi.substrate.scheduling.lifecycle import (
    TERMINAL_STAGES,
    ClockBudget,
    DualClock,
    ExecutionLifecycle,
    ExecutionStage,
    RunningSubstate,
    TeardownSubstate,
    WaitReason,
)

__all__ = [
    "ClockBudget",
    "DualClock",
    "ExecutionLifecycle",
    "ExecutionStage",
    "RunningSubstate",
    "TERMINAL_STAGES",
    "TeardownSubstate",
    "WaitReason",
]
