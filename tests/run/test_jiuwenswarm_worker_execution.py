# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Experiment Worker defaults and explicit execution selectors."""

import sys

import pytest
import yaml

from corsi.run.experiment import load_experiment, plan_experiment
from tests.support.paths import PROJECT


def test_official_hello_world_matches_the_default_broker_policy():
    config = load_experiment("builtin:hello_world/jiuwenswarm.yaml")["config"]
    policy = yaml.safe_load((PROJECT / "config/broker.yaml").read_text())["model"]
    target = config["agent"]["target"]
    assert config["system_prompt"].strip()
    assert target["reasoning_effort"] == policy["reasoning_effort"]
    assert target["max_calls"] <= policy["max_calls"]
    assert target["max_tokens"] <= policy["max_tokens"]


def test_builtin_hello_world_uses_the_public_jiuwenswarm_contract():
    config = load_experiment("builtin:hello_world/jiuwenswarm.yaml")["config"]
    assert config["agent"]["backend"] == "jiuwenswarm"
    assert config["system_prompt"].strip()
    assert config["benchmark"]["counts"] == dict(train=0, val=0, test=1)


@pytest.mark.parametrize("execution", [None, "broker", "process"])
def test_experiment_freezes_selected_worker_execution(tmp_path, monkeypatch, execution):
    value = yaml.safe_load((PROJECT / "experiments/harness-method-comparison/jiuwenswarm-searchqa-component-prompt.yaml").read_text())
    worker = value["agent"]["worker"]
    worker.pop("execution", None)
    if execution is not None:
        worker["execution"] = execution
    if execution != "process":
        worker.update(container_image="fixture:jiuwen", model_only_network=True,
                      trusted_model_gateway=True)
    monkeypatch.setattr("corsi.agents.jiuwenswarm.environment.load_environment", lambda _: dict(
        backend="jiuwenswarm", source_dir=str(tmp_path), python_executable=sys.executable))
    path = tmp_path / "experiment.yaml"
    path.write_text(yaml.safe_dump(value))
    plan = plan_experiment(path, tmp_path / "planned")
    frozen = plan["recipe"]["worker"]["client"]["config"]
    assert frozen["worker_execution"] == (execution or "broker")
    assert "execution" not in frozen
    if execution != "process":
        assert frozen["runtime_identity"]
    assert not (tmp_path / "planned").exists()


def test_experiment_defaults_to_container_without_worker_image(tmp_path):
    value = yaml.safe_load((PROJECT / "experiments/harness-method-comparison/jiuwenswarm-searchqa-component-prompt.yaml").read_text())
    value["agent"]["worker"].pop("execution")
    path = tmp_path / "experiment.yaml"
    path.write_text(yaml.safe_dump(value))
    resolved = load_experiment(path)
    assert resolved["roles"]["worker"]["execution"] == "container"
    assert resolved["roles"]["worker"]["image"] == "corsi-jiuwenswarm:latest"
