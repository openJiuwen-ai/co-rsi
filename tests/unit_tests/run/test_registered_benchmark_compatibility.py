# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Reject unsupported Benchmark and Harness combinations before preparation."""

from dataclasses import replace

import pytest
import yaml

from adapters.benchmarks.registry import BENCHMARKS
from corsi.run.experiment import load_experiment
from tests.unit_tests.run.experiment_profiles import write_experiment_profile


def test_incompatible_task_kind_is_rejected_before_preparation(tmp_path, monkeypatch):
    monkeypatch.setitem(
        BENCHMARKS, "workspace_fixture", replace(BENCHMARKS["aime"], task_kind="workspace")
    )
    path = write_experiment_profile(tmp_path / "experiment.yaml", "aime")
    config = yaml.safe_load(path.read_text())
    config["benchmark"]["use"] = "workspace_fixture"
    path.write_text(yaml.safe_dump(config))
    with pytest.raises(ValueError, match="task kind"):
        load_experiment(path)
