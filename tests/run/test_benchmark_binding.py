# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Data and method selection share matching baseline Task conditions."""

import pytest

from corsi.adapters.benchmarks.registry import BENCHMARKS
from tests.support.experiment_configs import configuration


@pytest.mark.parametrize("name", set(BENCHMARKS) - {"hello_world"})
def test_pair_and_registered_default(name):
    baseline = configuration(name, mode="baseline", dataset="sampled")
    evolution = configuration(name, dataset="sampled")
    assert baseline["loop"]["max_attempts"] == 0
    expected = {
        "aime": dict(train=30, val=10, test=20),
        "searchqa": dict(train=32, val=16, test=32),
    }.get(name, dict(train=2, val=2, test=2))
    assert evolution["benchmark"]["counts"] == expected
    assert evolution["training"] == dict(num_epochs=1, batch_size=20)
    assert evolution["evolution"]["strategy"] == "component_rca"
    assert evolution["agent"]["target"]["trusted_model_gateway"] is True
    for key in ("benchmark", "evaluation", "system_prompt"):
        assert baseline[key] == evolution[key]
    assert {k: v for k, v in baseline["agent"].items() if k != "worker"} == {
        k: v for k, v in evolution["agent"].items() if k != "worker"
    }
