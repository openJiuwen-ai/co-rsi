# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Supported MiniAgent profiles publish the files advertised to the planner."""

import pytest

from corsi.agents.miniagent import benchmark_files, materialize_benchmark


@pytest.mark.parametrize("profile", ["text", "benchmark-initial", "benchmark-evolution"])
def test_profile_inventory_matches_materialized_files(tmp_path, profile):
    root = materialize_benchmark(tmp_path / "candidate", profile=profile)
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    assert actual == set(benchmark_files(profile))
