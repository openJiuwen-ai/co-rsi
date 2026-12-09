# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Check authored editor and search limits for the published comparisons."""

import yaml

from tests.support.paths import PROJECT

STUDY = PROJECT / "examples/searchqa_harness/variants/jiuwenswarm-sampled"


def test_published_editor_limits_match_the_study():
    config = yaml.safe_load((STUDY / "jiuwenswarm-searchqa-ahe.yaml").read_bytes())
    assert config["benchmark"]["config"]["counts"] == {"train": 32, "val": 16, "test": 32}
    assert config["benchmark"]["config"]["seed"] == 42
    assert config["loop"]["max_attempts"] == 4
    flow = config["orchestrator"]["config"]
    assert flow["max_steps"] == 4 and flow["debugger_max_tasks"] == 8
    worker = config["agent"]["worker"]
    assert worker["backend"] == "liteagent"
    assert worker["edit_max_turns"] == 30 and worker["edit_timeout"] == 1200


def test_published_opro_candidate_budget_matches_the_study():
    config = yaml.safe_load((STUDY / "jiuwenswarm-searchqa-opro.yaml").read_bytes())
    assert config["loop"]["max_attempts"] == 4
    assert config["orchestrator"]["config"]["candidate_count"] == 4
