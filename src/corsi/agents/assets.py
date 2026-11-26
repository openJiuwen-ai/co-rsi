# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Locate the JiuwenSwarm environment inputs and the framework project metadata."""

from pathlib import Path

_AGENT = Path(__file__).resolve().parent
_PACKAGE = _AGENT.parent
_LOCATIONS = {
    "sources": _AGENT / "jiuwenswarm/sources.json",
    "jiuwen-lock": _AGENT / "jiuwenswarm/requirements-linux-py312.lock",
    "framework-project": (
        _PACKAGE.parents[1] / "pyproject.toml"
        if _PACKAGE.parent.name == "src"
        else _PACKAGE / "config/pyproject.toml"
    ),
}


def asset(name):
    try:
        path = _LOCATIONS[name]
    except KeyError:
        raise ValueError(f"Unknown Agent asset: {name}") from None
    if not path.is_file():
        raise FileNotFoundError(f"Missing Agent asset: {name}")
    return path
