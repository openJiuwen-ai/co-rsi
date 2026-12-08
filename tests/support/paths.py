# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Repository-owned test resource locations."""

import shutil
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]


def git_executable() -> Path:
    executable = shutil.which("git")
    if executable is None:
        raise FileNotFoundError("git executable not found")
    return Path(executable).absolute()
