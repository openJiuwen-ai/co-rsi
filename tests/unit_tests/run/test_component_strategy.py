# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Reuse A's component operators through native protocol and resource scopes."""

from corsi.run.evolution import compile_policy
from corsi.run.experiment import load_experiment
from tests.unit_tests.run.experiment_configurations import write_config


def test_public_yaml_strategy_and_full_epoch(tmp_path):
    config = load_experiment(write_config(tmp_path / "config.yaml", dataset="sampled"))["config"]
    assert config["benchmark"]["config"]["counts"] == dict(train=32, val=16, test=32)
    assert config["orchestrator"]["operators"]["rollout"]["config"]["batch_size"] == 20
    assert config["loop"]["max_attempts"] == 2
    assert "reflection_minibatch_size" not in config["evolution"]
    scope, operators = compile_policy(config, [], config["agent"]["components"])
    assert (
        operators["diagnose"]["name"] == "ComponentDiagnose"
        and operators["optimize"]["name"] == "ComponentOptimize"
    )
    assert "runtime/agent.py" in scope["editable"]
    assert operators["filter"]["name"] == "ResourceGuard"
