# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Experiment Worker defaults and explicit execution selectors."""

import pytest
import yaml

from corsi.adapters.workers.client import AgentClient
from corsi.run.broker_environment import required_capabilities, requirements
from corsi.run.experiment import load_experiment, plan_experiment
from tests.support.paths import PROJECT
from tests.unit_tests.agents.jiuwenswarm.planning_fixtures import _native


@pytest.mark.parametrize("execution", [None, "broker", "process"])
def test_experiment_freezes_selected_worker_execution(tmp_path, monkeypatch, execution):
    value = yaml.safe_load(
        (
            PROJECT / "examples/searchqa_harness/variants/jiuwenswarm-sampled"
            / "jiuwenswarm-searchqa-component-prompt.yaml"
        ).read_text()
    )
    worker = value["agent"]["worker"]
    worker.pop("execution", None)
    worker["max_calls"] = 4
    if execution is not None:
        worker["execution"] = execution
    if execution != "process":
        worker.pop("environment")
        worker.update(container_image="fixture:jiuwen", model_only_network=True, trusted_model_gateway=True)
    native = _native(tmp_path, monkeypatch)
    path = tmp_path / "experiment.yaml"
    path.write_text(yaml.safe_dump(value))
    plan = plan_experiment(path, tmp_path / "planned")
    recipe = plan["recipe"]
    frozen = recipe["worker"]["client"]["config"]
    assert frozen["worker_execution"] == (execution or "broker")
    assert "execution" not in frozen
    normalized = AgentClient.normalize_config(frozen, base_dir=tmp_path)
    assert normalized["backend"] == "jiuwenswarm" and normalized["model_api"] == "auto"
    assert normalized["max_turns"] == 1 and normalized["max_calls"] == 4
    assert normalized["model_env"] == "WORKER_MODEL_NAME" and normalized["upstream_stream"]
    if execution == "process":
        assert "container_image" not in normalized
        assert normalized["source_dir"] == native["source_dir"]
        assert normalized["python_executable"] == native["python_executable"]
        target = recipe["target"]["adapter"]["config"]
        assert target["container_image"] == "corsi-jiuwenswarm:latest"
        assert not {"environment", "source_dir", "python_executable"} & target.keys()
    else:
        assert frozen["runtime_identity"]
        assert all(normalized[key] is None for key in ("environment", "source_dir", "python_executable"))
        assert "jiuwenswarm_worker" in required_capabilities(list(requirements(recipe)))
    assert not (tmp_path / "planned").exists()


def test_experiment_defaults_to_container_without_worker_image(tmp_path):
    value = yaml.safe_load(
        (
            PROJECT / "examples/searchqa_harness/variants/jiuwenswarm-sampled"
            / "jiuwenswarm-searchqa-component-prompt.yaml"
        ).read_text()
    )
    value["agent"]["worker"].pop("execution")
    value["agent"]["worker"].pop("environment")
    path = tmp_path / "experiment.yaml"
    path.write_text(yaml.safe_dump(value))
    resolved = load_experiment(path)
    assert resolved["roles"]["worker"]["execution"] == "container"
    assert resolved["roles"]["worker"]["image"] == "corsi-jiuwenswarm:latest"
