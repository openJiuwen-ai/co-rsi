# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Baseline and evolution inherit the same requested split counts."""

import pytest

from corsi.run.experiment import load_experiment
from tests.unit_tests.run.experiment_configurations import entry, write_single_config


@pytest.mark.parametrize(
    "counts", [dict(train=12, val=4, test=16), dict(train=32, val=16, test=32)]
)
def test_custom_size_is_inherited_by_baseline(tmp_path, counts):
    for mode in ("baseline", "evolution"):
        value = entry("searchqa", mode=mode, dataset="sampled")
        value["overrides"] = dict(
            benchmark=dict(config=dict(counts=counts)), training=dict(batch_size=8)
        )
        path = tmp_path / (mode + ".yaml")
        write_single_config(path, value)
        config = load_experiment(path)["config"]
        assert config["benchmark"]["config"]["counts"] == counts
        assert config["loop"]["max_attempts"] == (
            0 if mode == "baseline" else (counts["train"] + 7) // 8
        )
