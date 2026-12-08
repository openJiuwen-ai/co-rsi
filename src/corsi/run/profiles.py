# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Resolve the official case catalog in a checkout or an installed package."""

import json
from pathlib import Path

_PACKAGE = Path(__file__).resolve().parents[1]
_SOURCE_ROOT = _PACKAGE.parents[1] if _PACKAGE.parent.name == "src" else _PACKAGE


def official_cases(root=None):
    root = _SOURCE_ROOT if root is None else Path(root)
    return json.loads((root / "config" / "official_cases.json").read_text(encoding="utf-8"))


def profile_path(name):
    catalog = official_cases()
    try:
        relative = catalog["configurations"][catalog.get("configuration_aliases", {}).get(name, name)]
    except KeyError:
        raise ValueError(f"Unknown official configuration: builtin:{name}") from None
    path = _SOURCE_ROOT / relative
    if not path.is_file():
        raise FileNotFoundError(f"Missing official configuration: {path}")
    return path
