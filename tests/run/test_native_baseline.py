# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Native baseline configuration, resource selection and transport boundaries."""

import pytest
import yaml

from corsi.adapters.shared.native_options import native_llm, normalize_native
from corsi.adapters.workers.client import AgentClient
from corsi.agents.miniagent import materialize_benchmark
from corsi.run.experiment import ExperimentError
from corsi.run.experiment import load_legacy_experiment as load_experiment
from tests.support.paths import PROJECT


def test_config_reaches_native_model_and_preserves_default_profile(tmp_path, monkeypatch):
    for name in ("aime", "searchqa", "hotpotqa", "nq", "triviaqa", "musique"):
        config = load_experiment(PROJECT / f"tests/fixtures/native-baseline/{name}.yaml")["config"]
        target = normalize_native(dict(config["agent"]["target"], backend="miniagent"), PROJECT)
        for key, value in dict(
            OPENAI_API_KEY="local-key",
            OPENAI_BASE_URL="http://local",
            MODEL_NAME="deepseek-v4-flash",
        ).items():
            monkeypatch.setenv(key, value)
        llm = native_llm(target)
        assert llm["reasoning_effort"] == "high" and llm["llm_max_retries"] == 1
        assert llm["max_tokens"] == 16384 and llm["model_name"] == "deepseek-v4-flash"
        assert target["max_turns"] == 10 and target["timeout"] == 300
        assert target["enable_file_tools"] and target["model_only_network"]
        assert (
            config["loop"]["max_attempts"] == 0
            and config["evaluation"]["recovery"]["max_retries"] == 0
        )
    source = materialize_benchmark(tmp_path / "default")
    assert not yaml.safe_load((source / "agent.yaml").read_text())["tools"]
    with pytest.raises(ValueError, match="Worker"):
        AgentClient(container_image="example", backend="miniagent", enable_file_tools=True)


def test_native_profile_requires_isolation_and_cannot_evolve(tmp_path):
    for override in (
        dict(loop=dict(max_attempts=1)),
        dict(agent=dict(target=dict(container_image=""))),
        dict(agent=dict(target=dict(enable_file_tools=False))),
        dict(agent=dict(target=dict(model_only_network=False))),
    ):
        path = tmp_path / "bad.yaml"
        path.write_text(
            yaml.safe_dump(
                dict(extends=str(PROJECT / "tests/fixtures/native-baseline/aime.yaml"), **override)
            )
        )
        with pytest.raises((ValueError, ExperimentError)):
            load_experiment(path)
