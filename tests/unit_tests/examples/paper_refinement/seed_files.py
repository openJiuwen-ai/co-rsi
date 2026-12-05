# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Read the published Paper refinement seed using repository-relative paths."""

from tests.support.paths import PROJECT

CASE = PROJECT / "examples/paper_refinement/seed"


def case_files():
    return {
        path.relative_to(CASE).as_posix(): path.read_bytes()
        for path in sorted(CASE.rglob("*"))
        if path.is_file()
    }
