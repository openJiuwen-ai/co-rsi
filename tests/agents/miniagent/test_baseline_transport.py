# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Native baseline configuration, resource selection and transport boundaries."""

import asyncio
import base64
import json

import pytest

from corsi.adapters.targets.harness import broker as broker_target
from corsi.agents.miniagent import materialize_benchmark
from corsi.agents.miniagent.runner import MiniAgentAdapter


def test_transport_contains_only_resources_and_public_question(tmp_path, monkeypatch):
    source = materialize_benchmark(tmp_path / "source", profile="benchmark-initial")
    (tmp_path / "private-answer.txt").write_text("PRIVATE_CANARY")
    captured = []

    class Client:
        def execute(self, request, **kwargs):
            captured.append(request)
            raise RuntimeError("payload captured before dispatch")

    monkeypatch.setattr(broker_target, "client_from_environment", Client)
    adapter = MiniAgentAdapter(
        dict(
            api_key="real-key-canary",
            base_url="http://private-provider",
            model_name="fixture",
            max_tokens=128,
        ),
        max_turns=10,
        timeout=300,
        container_image="local:test",
    )
    with pytest.raises(RuntimeError, match="payload captured"):
        asyncio.run(broker_target.run_task(adapter, source, "PUBLIC_QUESTION"))
    data = json.loads(base64.b64decode(captured[0]["files"]["corsi-task-request.json"]))
    assert data["question"] == "PUBLIC_QUESTION"
    assert "PRIVATE_CANARY" not in json.dumps(data) and "private-answer.txt" not in data["files"]
    assert "real-key-canary" not in json.dumps(captured) and "private-provider" not in json.dumps(
        captured
    )
    assert data["config"]["api_key"] == "task-local-placeholder"
    assert captured[0]["profile"] == "container"
    (source / "outside").symlink_to(tmp_path / "private-answer.txt")
    with pytest.raises(ValueError, match="links"):
        asyncio.run(broker_target.run_task(adapter, source, "PUBLIC_QUESTION"))
    assert len(captured) == 1
