# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Built-in execution backends; independent of the evolution kernel."""

DEFAULT_AGENT = "miniagent"

__all__ = ["MiniAgent", "DEFAULT_AGENT"]


def __getattr__(name):
    if name == "MiniAgent":
        from corsi.agents.miniagent import MiniAgent

        return MiniAgent
    raise AttributeError(f"{__name__!r} has no attribute {name!r}")
