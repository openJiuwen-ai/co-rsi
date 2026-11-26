# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Behavior evidence for registered Codex resources, subprocess and Responses wire."""

import json

import pytest

from corsi.agents.codex import materialize_benchmark
from corsi.agents.codex.runner import CodexAdapter


@pytest.mark.parametrize("allowed", [False, True])
def test_search_policy_crosses_broker_payload(tmp_path, monkeypatch, allowed):
    from corsi.adapters.targets.harness import broker as broker_target
    from corsi.substrate.sandbox.payload import decode_files

    source = materialize_benchmark(tmp_path / "source")
    captured = []

    class CapturedRequestError(Exception):
        pass

    class Client:
        def execute(self, request, **kwargs):
            captured.append(json.loads(decode_files(request["files"])["corsi-task-request.json"]))
            raise CapturedRequestError

    monkeypatch.setattr(broker_target, "client_from_environment", Client)
    adapter = CodexAdapter(
        dict(model_name="test", api_key="fixture", base_url="http://provider.invalid/v1"),
        container_image="local:test",
        model_only_network=True,
        trusted_model_gateway=True,
        upstream_stream=True,
        allow_web_search=allowed,
    )
    with pytest.raises(CapturedRequestError):
        adapter.run_task(source, "Question with supplied context.", tmp_path)
    assert captured[0]["allow_web_search"] is allowed
    assert captured[0]["backend"] == "codex"
