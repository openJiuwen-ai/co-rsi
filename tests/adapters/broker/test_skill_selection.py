# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""YAML scopes and actual native resource selection, independent of Skill names."""

import asyncio
from types import SimpleNamespace

import pytest
import yaml

from corsi.agents.jiuwenswarm import materialize_benchmark


def test_formal_broker_uses_agent_selection_without_fixed_skill_name(tmp_path, monkeypatch):
    from corsi.adapters.targets.harness import broker as broker_target

    source = materialize_benchmark(tmp_path / "source", profile="resources")
    old = next((source / "skills").iterdir())
    old.rename(source / "skills/format_rules")
    skill = source / "skills/format_rules/SKILL.md"
    skill.write_text("---\nname: format_rules\ndescription: Format.\n---\nPublic format.\n")
    (source / "agent.yaml").write_text(
        yaml.safe_dump(dict(mode="agent.work.normal", tools=["read_file"], skills=["format_rules"]))
    )

    class ReachedTransportError(Exception):
        pass

    def stop():
        raise ReachedTransportError()

    monkeypatch.setattr(broker_target, "client_from_environment", stop)
    adapter = SimpleNamespace(
        name="jiuwenswarm",
        prompt_profile="qa_skill_v1",
        timeout=5,
        llm_config=dict(
            api_key="placeholder", base_url="http://localhost", model_name="local", max_tokens=32
        ),
        gateway_reasoning_effort=None,
        max_turns=3,
        max_calls=4,
        upstream_stream=True,
        container_image="test-image",
    )
    with pytest.raises(ReachedTransportError):
        asyncio.run(broker_target.run_task(adapter, source, "Public question"))
    adapter.prompt_profile = "qa_text_v1"
    with pytest.raises(ValueError, match="policy"):
        asyncio.run(broker_target.run_task(adapter, source, "Public question"))
