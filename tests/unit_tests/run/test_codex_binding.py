# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Behavior evidence for registered Codex resources, subprocess and Responses wire."""

from corsi.run.experiment import load_experiment, plan_experiment


def test_composed_entry_and_old_defaults():
    for mode, attempts in [("baseline", 0), ("evolution", 1)]:
        path = {"baseline": "builtin:hello_world/codex.yaml",
                "evolution": "tests/fixtures/evolution/codex-searchqa.yaml"}[mode]
        config = load_experiment(path)["config"]
        assert config["agent"]["backend"] == "codex"
        assert config["agent"]["target"]["allow_web_search"] is False
        assert config["loop"]["max_attempts"] == attempts
        assert config["system_prompt"] == ""
        recipe = plan_experiment(path, "/tmp/not-created-codex-test")["recipe"]
        assert recipe["target"][
            "adapter"
        ]["config"]["container_image"] == config["agent"]["target"]["container_image"]
        if attempts:
            worker = recipe["worker"]["client"]["config"]
            assert worker["backend"] == "codex"
            assert worker["container_image"] == config["agent"]["target"]["container_image"]
            assert worker["max_calls"] == 8
            assert recipe["worker"]["client"]["name"] == "AgentClient"
        else:
            assert recipe["worker"] is None
    from corsi.agents.registry import harness

    assert harness("liteagent").wire_api == "chat_completions"
    assert harness("jiuwenswarm").wire_api == "chat_completions"
    assert harness("codex").worker == "corsi.adapters.workers.codex:CodexWorker"
    assert harness("codex").target == "corsi.adapters.targets.harness.agent:AgentTarget"


def test_retired_python_core_recipe_and_changed_runtime_identity_fail(tmp_path):
    import pytest
    import yaml

    from corsi.run.experiment import ExperimentError

    path = "builtin:hello_world/codex.yaml"
    config = load_experiment(path)["config"]
    config["agent"]["components"] = {"code": ["python_core/loop.py"]}
    legacy = tmp_path / "legacy.yaml"
    legacy.write_text(yaml.safe_dump(config))
    with pytest.raises(ExperimentError, match="Python-core Codex snapshots are retired"):
        plan_experiment(legacy, tmp_path / "run")

    config = load_experiment(path)["config"]
    config["agent"]["target"]["runtime_identity"]["version"] = "0.147.0"
    legacy.write_text(yaml.safe_dump(config))
    with pytest.raises(ExperimentError, match="Frozen official Codex runtime identity differs"):
        plan_experiment(legacy, tmp_path / "run")
