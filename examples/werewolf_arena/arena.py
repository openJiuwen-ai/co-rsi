# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Compatibility import for the task-owned arena."""
import sys
from .task.context.game import arena as implementation
sys.modules[__name__] = implementation
