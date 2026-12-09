# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Offline pair audit through prepared public experiment directories."""

import pytest

from tests.support.paths import PROJECT

pytestmark = pytest.mark.unit


def test_a_configuration_has_no_legacy_strategy_ancestors():
    from corsi.run.experiment import load_experiment

    path = PROJECT / "examples/searchqa_harness/variants/jiuwenswarm-sampled/jiuwenswarm-searchqa-component.yaml"
    result = load_experiment(path)
    assert all("/tests/" not in s["path"].replace("\\", "/") for s in result["sources"])
    assert result["config"]["evolution"]["strategy"] == "component_rca"
    assert result["config"]["orchestrator"]["operators"]["rollout"]["name"] == "EpochBatchSampler"
    assert result["config"]["orchestrator"]["operators"]["rollout"]["config"]["batch_size"] == 8
