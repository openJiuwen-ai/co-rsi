# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Harness capability, actual Worker and frozen native configuration assembly."""

import pytest

from corsi.agents.registry import harness
from corsi.run.experiment import load_experiment, plan_experiment
from tests.unit_tests.run.experiment_configurations import write_config
from tests.unit_tests.agents.jiuwenswarm.planning_fixtures import _native


def test_jiuwen_ahe_rejects_retired_evolution_agent_field(tmp_path):
    path = tmp_path / "invalid.yaml"
    with pytest.raises(ValueError, match="agent: Unknown field"):
        write_config(
            path,
            method="ahe",
            harness="jiuwenswarm",
            dataset="sampled",
            overrides=dict(
                evolution=dict(
                    agent=dict(backend="command", command="unused-editor", args=["{prompt_file}"])
                )
            ),
        )
        load_experiment(path)


def test_jiuwen_ahe_accepts_shared_nullable_budget_without_expanding_permissions(
    tmp_path, monkeypatch
):
    _native(tmp_path, monkeypatch)
    path = tmp_path / "ahe.yaml"
    write_config(path, method="ahe", harness="jiuwenswarm", dataset="sampled")
    plan = plan_experiment(path, tmp_path / "not-created")
    config, recipe = plan["resolved"]["config"], plan["recipe"]
    assert config["evolution"]["edit_budget"] is None
    assert config["orchestrator"]["config"]["max_steps"] == 5
    assert config["orchestrator"]["config"]["debugger_max_tasks"] == 10
    assert recipe["orchestrator"]["use"] == "ahe"
    assert recipe["orchestrator"]["operators"]["optimize"]["workspace"]["max_operations"] is None
    assert recipe["scope"] == dict(
        editable=["agent.yaml", "prompts/**", "skills/**"],
        readonly=[],
        no_access=list(harness("jiuwenswarm").no_access),
    )
    worker = recipe["worker"]["client"]
    assert worker["name"] == "AgentClient" and worker["config"]["backend"] == "liteagent"
    assert worker["config"]["edit_max_turns"] == 30 and worker["config"]["edit_timeout"] == 1200
