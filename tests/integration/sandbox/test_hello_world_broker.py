# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Public installed CLI and official Docker Harnesses with model substitutes."""

import base64
import json
import os
import subprocess

import pytest
import yaml

from corsi.run.profiles import profile_path
from tests.support.paths import PROJECT
from tests.integration.sandbox import (
    test_claude_sdk_broker as claude_suite,
    test_codex_sdk_broker as codex_suite,
    test_dsh_sdk_broker as dsh_suite,
    test_pi_cli_broker as pi_suite,
)
from tests.integration.sandbox.test_claude_sdk_broker import claude as claude
from tests.integration.sandbox.test_codex_sdk_broker import docker_codex as docker_codex
from tests.integration.sandbox.test_dsh_sdk_broker import dsh as dsh
from tests.integration.sandbox.test_pi_cli_broker import pi as pi
from tests.support.codex_provider import events, provider


@pytest.mark.parametrize("backend,fixture,reply,gateway", [
    ("codex", "docker_codex", events, codex_suite.adapter_for),
    ("dsh", "dsh", dsh_suite.messages_reply, dsh_suite.gateway),
    ("pi", "pi", pi_suite.chat_reply, pi_suite.gateway),
    ("claude", "claude", claude_suite.messages_reply, claude_suite.gateway),
])
def test_installed_hello_world_scores_and_resumes(
    backend, fixture, reply, gateway, request, tmp_path, monkeypatch,
):
    python = os.environ.get("CORSI_INSTALLED_PYTHON")
    if not python:
        pytest.skip("Select the installed wheel interpreter")
    broker, options = request.getfixturevalue(fixture)
    logs = []
    broker_logs = broker.logs

    def observed_logs(*args, **kwargs):
        observed = broker_logs(*args, **kwargs)
        result = observed.get("result", observed)
        if result.get("logs") and result.get("exit_code") != 0:
            logs.append(base64.b64decode(result["logs"]).decode(errors="replace"))
        return observed

    monkeypatch.setattr(broker, "logs", observed_logs)
    image = options if backend == "codex" else options["container_image"]
    if backend == "codex":
        monkeypatch.setenv("MODEL_NAME", "codex-test")
    for name in ("OPENAI_API_KEY", "OPENAI_BASE_URL", "WORKER_MODEL_NAME", "PYTHONPATH"):
        monkeypatch.delenv(name, raising=False)

    def cli(*args):
        run = subprocess.run(
            [python, "-m", "corsi", *map(str, args), "--format", "json"],
            cwd=tmp_path, capture_output=True, text=True, timeout=120,
        )
        assert run.returncode == 0, (run.stdout, run.stderr, logs)
        return json.loads(run.stdout)

    key = f"hello_world/{backend}.yaml"
    builtin = "builtin:" + key
    parsed = cli("agent", "plan", "--config", builtin)["config"]
    assert parsed["agent"]["backend"] == backend
    assert parsed["benchmark"]["counts"] == dict(train=0, val=0, test=1)
    example = yaml.safe_load(profile_path(key).read_bytes())
    example["agent"]["target"]["container_image"] = image
    path = tmp_path / "example.yaml"
    path.write_text(yaml.safe_dump(example))

    with provider([reply("  Hello World  "), reply("Hello World!")], host="0.0.0.0") as (
        url, requests
    ):
        if backend == "codex":
            gateway(broker, image, url)
        else:
            gateway(broker, url)
        policy = yaml.safe_load((PROJECT / "config/broker.yaml").read_bytes())["model"]
        for configured in broker.gateways.values():
            configured["llm"].update(
                max_tokens=policy["max_tokens"], reasoning_effort=policy["reasoning_effort"]
            )
            configured["max_calls"] = policy["max_calls"]
        for label, expected in (("exact", 1), ("extra-punctuation", 0)):
            root = tmp_path / label
            entry = builtin if expected and parsed["agent"]["target"]["container_image"] == image else path
            result = cli("evaluate", "--config", entry, "--output", root, "--offline")
            assert result["final_complete"] and result["metrics"]["correct"] == expected
            count = len(requests)
            archive = root / "run/archive.jsonl"
            committed = archive.read_bytes()
            assert cli("evaluate", "--resume", "--output", root)["metrics"] == result["metrics"]
            assert archive.read_bytes() == committed and len(requests) == count
            recipe = yaml.safe_load((root / "input/recipe.yaml").read_bytes())
            assert recipe["worker"] is None and not (root / "input/dataset").exists()
            private, = root.rglob("hello-world-answer.json")
            assert "private" in private.relative_to(root).parts
            assert json.loads(private.read_bytes())["hello-world"]["expected"] == "Hello World"
            identity = parsed["agent"]["target"]["runtime_identity"]
            trace = next(root.rglob("agent-outputs/*.json"))
            assert any(
                step.get("release") == identity or step.get("record", {}).get("release") == identity
                for step in json.loads(trace.read_bytes())["trace"]
            )
            report = cli("report", "--output", root)
            scored, = report["evaluations"]
            assert scored["split"] == "test" and scored["valid"] == scored["planned"] == 1
            assert scored["failure_scored"] == 0
            assert not report["attempts"]
    assert len(requests) == 2
    assert all("请仅输出 Hello World" in json.dumps(body, ensure_ascii=False) for _, body in requests)
