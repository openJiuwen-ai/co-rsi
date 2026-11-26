# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Separate algorithm configuration, operator bindings and runtime capabilities."""

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class OrchestrationContext:
    config: Mapping
    operators: object
    runtime: object
    root: str
