# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Published SearchQA full-pool comparison conditions."""

import pytest

from corsi.run.experiment import load_experiment
from tests.support.paths import PROJECT

ROOT = PROJECT / "examples/searchqa_harness/variants/liteagent-full"


@pytest.mark.parametrize("method", ["gepa", "opro", "ace", "ahe"])
def test_searchqa_full_pool_method_defaults(method):
    config = load_experiment(
        ROOT / f"liteagent-searchqa-{method}-full.yaml"
    )["config"]
    assert config["benchmark"]["config"]["counts"] == dict(train="all", val="all", test="all")
    assert config["loop"]["max_attempts"] == 3
    assert config["loop"]["budget"]["token_limit"] is None
    if method == "opro":
        assert "search" not in config["evolution"]
        return
    assert "search" not in config["evolution"]
    algorithm = config["orchestrator"]["config"]
    assert algorithm["max_iterations" if method == "gepa" else "max_steps"] == 3
