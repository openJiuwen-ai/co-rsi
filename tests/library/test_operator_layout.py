# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Root-level modules are reserved for shared package infrastructure."""

from tests.support.paths import PROJECT


def test_operator_helpers_are_organized_by_consumers():
    assert {path.name for path in (PROJECT / "library/operators").glob("*.py")} == {
        "__init__.py",
        "_artifact_task.py",
    }
