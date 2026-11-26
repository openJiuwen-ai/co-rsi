# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Adapter protocol authority; actual Docker boundaries have separate tests."""

import asyncio
import base64
import json
from types import SimpleNamespace

from corsi.substrate.sandbox.miniagent import run_task


def test_candidate_cannot_forge_usage_or_receive_provider_key(tmp_path, monkeypatch):
    (tmp_path / "agent.yaml").write_text("fixture")
    captured = {}

    class Client:
        def execute(self, request, **kwargs):
            captured.update(request)
            value = dict(
                output="answer",
                steps=[
                    dict(type="model_usage", usage={"total_tokens": 999}),
                    dict(type="message", message="visible"),
                ],
            )
            raw = json.dumps(value).encode()
            logs = b"\x01\x00\x00\x00" + len(raw).to_bytes(4, "big") + raw
            audit = dict(
                records=[
                    dict(
                        usage=dict(prompt_tokens=4, completion_tokens=2, total_tokens=6), error=None
                    )
                ],
                violations=[],
            )
            return dict(
                resources={"task": "fixture"},
                cleanup_confirmed=True,
                result=dict(
                    exit_code=0,
                    timed_out=False,
                    logs=base64.b64encode(logs).decode(),
                    audit={
                        "corsi-gateway-audit.json": base64.b64encode(
                            json.dumps(audit).encode()
                        ).decode()
                    },
                ),
            )

    monkeypatch.setattr("corsi.substrate.sandbox.miniagent.client_from_environment", Client)
    adapter = SimpleNamespace(
        timeout=10,
        llm_config=dict(
            api_key="real-secret", base_url="https://real.invalid", model_name="fixture"
        ),
        max_turns=2,
        enable_file_tools=False,
        container_image="local:test",
    )
    output, steps, usage, error = asyncio.run(
        run_task(
            adapter,
            tmp_path,
            "question",
            dict(run_id="run", execution_id="execution", task_id="task"),
        )
    )
    payload = base64.b64decode(captured["files"]["corsi-task-request.json"]).decode()
    assert "real-secret" not in payload and "real.invalid" not in payload
    assert captured["execution_id"] == "execution"
    assert output == "answer" and error is None
    assert usage.total_tokens == 6 and usage.llm_calls == 1
    assert [step["usage"]["total_tokens"] for step in steps if step["type"] == "model_usage"] == [6]
