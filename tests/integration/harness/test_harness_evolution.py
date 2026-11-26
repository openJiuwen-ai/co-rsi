# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Three actual native Agent attempts: promote, reject, preserve, final audit.

The local HTTP provider controls lifecycle behavior, not benchmark quality.
"""

import io
import json
from contextlib import redirect_stderr, redirect_stdout

import pytest
import yaml

from corsi.cli import main
from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import load_recipe
from corsi.substrate.reporting import read_report
from tests.support.harness import prepare
from tests.support.miniagent_http import provider


def test_three_attempts_preserve_promoted_parent_and_keep_test_out_of_worker(tmp_path, monkeypatch):
    path = prepare(tmp_path / "prepared")
    config = yaml.safe_load(path.read_text())
    config["loop"]["max_attempts"] = 3
    test = path.parent / "tasks/test.jsonl"
    test.write_text(
        json.dumps(
            dict(
                task_id="test-probe",
                group="independent-final-family",
                prompt="TEST_ONLY_PUBLIC: reply ok",
                expected="ok",
                grading="exact",
            )
        )
        + "\n"
    )
    config["evaluation"]["benchmark"]["config"]["test"] = "tasks/test.jsonl"
    path.write_text(yaml.safe_dump(config))
    agent = path.parent / "source/agent.yaml"
    settings = yaml.safe_load(agent.read_text())
    settings["skills"] = []
    agent.write_text(yaml.safe_dump(settings))
    requests, proposals = [], []

    def transform(response):
        request = requests[-1]
        messages = request["messages"]
        text = str(messages)
        can_edit = any(
            tool["function"]["name"] == "write_file" for tool in request.get("tools", [])
        )
        choice = response["choices"][0]
        if can_edit and not any(message["role"] == "tool" for message in messages):
            version = len(proposals) + 1
            proposals.append(version)
            choice.update(
                finish_reason="tool_calls",
                message=dict(
                    role="assistant",
                    content=None,
                    tool_calls=[
                        dict(
                            id="edit",
                            type="function",
                            function=dict(
                                name="write_file",
                                arguments=json.dumps(
                                    dict(
                                        path="prompts/system.md",
                                        content=f"INTEGRATION_VERSION_{version}",
                                    )
                                ),
                            ),
                        )
                    ],
                ),
            )
        elif can_edit:
            choice["message"]["content"] = "done"
        elif "Analyze Train feedback" in text:
            choice["message"]["content"] = "Use a general strategy and retain correct behavior."
        elif "TEST_ONLY_PUBLIC" in text:
            choice["message"]["content"] = "ok"
        elif "INTEGRATION_VERSION_1" in text or "INTEGRATION_VERSION_3" in text:
            answers = [
                ("18 + 24", "42"),
                ("1.25 times 2", "2.5"),
                ("9 greater than 12", "false"),
                ("person's name is Lin", '{"name":"Lin"}'),
            ]
            choice["message"]["content"] = next(
                (answer for prompt, answer in answers if prompt in text), "wrong"
            )
        else:
            choice["message"]["content"] = "wrong"

    with provider(transform=transform) as (llm, recorded):
        requests = recorded
        for key, value in (
            ("OPENAI_API_KEY", llm["api_key"]),
            ("OPENAI_BASE_URL", llm["base_url"]),
            ("MODEL_NAME", llm["model_name"]),
        ):
            monkeypatch.setenv(key, value)
        with create_run(load_recipe(path), run_dir=tmp_path / "run") as run:
            with pytest.raises(ValueError, match="final"):
                run.evaluate(run.root_id, "test", evaluation_id="too-early")
            result = run.run()
            events = [attempt["terminal"]["event"] for attempt in result["attempts"]]
            assert [event["status"] for event in events] == [
                "promoted",
                "rejected_gate",
                "rejected_gate",
            ]
            selected = events[0]["candidate"]["snapshot_id"]
            assert result["selected_version"] == selected
            assert all(event["parent"]["snapshot_id"] == selected for event in events[1:])
            assert not any("TEST_ONLY_PUBLIC" in str(request["messages"]) for request in requests)
            audit = run.evaluate(selected, "test", evaluation_id="final-blind-1")
            assert audit["complete"] and audit["metrics"]["correct"] == 1
        worker_requests = [
            request
            for request in requests
            if "Analyze Train feedback" in str(request["messages"])
            or any(tool["function"]["name"] == "write_file" for tool in request.get("tools", []))
        ]
        assert worker_requests and all(
            "TEST_ONLY_PUBLIC" not in str(request["messages"])
            and "9 greater than 12" not in str(request["messages"])
            and "person's name is Lin" not in str(request["messages"])
            for request in worker_requests
        )
        before = len(requests)
        with resume_run(tmp_path / "run") as run:
            assert run.run() == result
            assert run.evaluate(selected, "test", evaluation_id="final-blind-1") == audit
        assert len(requests) == before
    assert proposals == [1, 2, 3]


def test_public_run_final_audit_is_explicit_cumulative_and_idempotent(tmp_path, monkeypatch):
    path = prepare(tmp_path / "prepared")
    config = yaml.safe_load(path.read_text())
    config["loop"]["max_attempts"] = 0
    (path.parent / "tasks/test.jsonl").write_text(
        json.dumps(
            dict(
                task_id="test-cli",
                group="test-cli-family",
                prompt="Final independent probe",
                expected="42",
            )
        )
        + "\n"
    )
    config["evaluation"]["benchmark"]["config"]["test"] = "tasks/test.jsonl"
    path.write_text(yaml.safe_dump(config))

    def command(*flags):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(
                ["run", "--resume", "--output", str(tmp_path / "run"), "--format", "json", *flags]
            )
        assert code == 0, stderr.getvalue()
        return json.loads(stdout.getvalue())

    with provider() as (llm, requests):
        for key, value in (
            ("OPENAI_API_KEY", llm["api_key"]),
            ("OPENAI_BASE_URL", llm["base_url"]),
            ("MODEL_NAME", llm["model_name"]),
        ):
            monkeypatch.setenv(key, value)
        with create_run(load_recipe(path), run_dir=tmp_path / "run"):
            pass
        original = command()
        assert "final_audit" not in original
        before = len(requests)
        result = command("--audit-final")
        assert result["final_audit"]["complete"]
        assert result["final_audit"]["metrics"]["correct"] == 1
        assert len(requests) > before
        assert result["usage"] == read_report(tmp_path / "run")["usage"]
        assert result["usage"]["known_tokens"] > original["usage"]["known_tokens"]
        count = len(requests)
        for key in ("OPENAI_API_KEY", "OPENAI_BASE_URL", "MODEL_NAME"):
            monkeypatch.delenv(key, raising=False)
        assert read_report(tmp_path / "run")["usage"] == result["usage"]
        from corsi.doctor import PreflightError

        with pytest.raises(PreflightError, match="model.credentials"):
            with resume_run(tmp_path / "run"):
                pytest.fail("Resume bypassed required startup credentials")
        for key, value in (
            ("OPENAI_API_KEY", llm["api_key"]),
            ("OPENAI_BASE_URL", llm["base_url"]),
            ("MODEL_NAME", llm["model_name"]),
        ):
            monkeypatch.setenv(key, value)
        assert command("--audit-final") == result
        assert len(requests) == count


def test_final_audit_does_not_run_when_evolution_budget_stops(tmp_path, monkeypatch):
    path = prepare(tmp_path / "prepared")
    config = yaml.safe_load(path.read_text())
    config["loop"]["budget"] = dict(token_limit=0)
    path.write_text(yaml.safe_dump(config))
    for key, value in dict(
        OPENAI_API_KEY="offline-fixture",
        OPENAI_BASE_URL="https://example.invalid/v1",
        MODEL_NAME="offline",
    ).items():
        monkeypatch.setenv(key, value)
    with create_run(load_recipe(path), run_dir=tmp_path / "run"):
        pass
    stdout, stderr = io.StringIO(), io.StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        code = main(
            [
                "run",
                "--resume",
                "--output",
                str(tmp_path / "run"),
                "--format",
                "json",
                "--audit-final",
            ]
        )
    assert code == 1, stderr.getvalue()
    result = json.loads(stdout.getvalue())
    assert result["final_audit"] == dict(status="not_started", reason="evolution_incomplete")
    assert result["usage"]["known_tokens"] == 0
