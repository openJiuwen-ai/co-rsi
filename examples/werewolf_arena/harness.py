# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Compatibility import for task-owned harness execution."""
import sys
from .task.context.game import harness as implementation
sys.modules[__name__] = implementation
