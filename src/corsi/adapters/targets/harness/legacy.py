# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Compatibility entry point for saved SnapshotHarness Recipes."""

from corsi.adapters.targets.harness.agent import AgentTarget
from corsi.adapters.targets.harness.agent import classify_failure as classify_failure


class SnapshotHarness(AgentTarget):
    validate_candidate = None
