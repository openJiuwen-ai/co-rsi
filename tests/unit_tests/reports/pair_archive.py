# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared test components for pair archive."""

import pytest

from tests.unit_tests.reports.pair_conditions import config, prepared


@pytest.fixture(name="pair")
def pair(tmp_path):
    resources = {"skills/main/SKILL.md": b"Fixed skill"}
    return [
        prepared(tmp_path / case, config(name=case, attempts=attempts), resources=resources)
        for case, attempts in (("baseline", 0), ("candidate", 1))
    ]
