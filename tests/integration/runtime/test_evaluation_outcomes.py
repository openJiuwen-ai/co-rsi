# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Native HTTP recovery rules plus representative supervised end-to-end flows."""

import json

import pytest
import yaml

from corsi.kernel.assembly import create_run
from corsi.kernel.recipe import load_recipe
from corsi.substrate.reporting import read_report
from tests.support.evaluation_recovery_fixtures import environment, recipe
from tests.support.miniagent_http import provider


def test_transient_retry_keeps_unknown_usage_and_finishes(tmp_path, monkeypatch, direct_evaluation):
    path = recipe(tmp_path, count=2)
    with provider(failures=1) as (llm, requests):
        environment(monkeypatch, llm)
        with create_run(load_recipe(path), run_dir=tmp_path / "run") as run:
            assert run.evaluate_frozen()["reason"] == "evaluation_only"
        report = read_report(tmp_path / "run")
        assert len(requests) == 3 and all(r["max_tokens"] == 16 for r in requests)
        assert report["evaluations"][0]["valid"] == 2
        assert report["usage"]["known_calls"] == 3
        assert report["usage"]["incomplete_usage"] - report["usage"]["unmetered"] == 1
        assert report["usage"]["unmetered"] == 2


def test_exhausted_retry_continues_next_task(tmp_path, monkeypatch, direct_evaluation):
    path = recipe(tmp_path, retries=1, count=2)
    calls = 0

    def transform(response):
        nonlocal calls
        calls += 1
        if calls <= 2:
            response["choices"][0]["finish_reason"] = "length"

    with provider(transform=transform) as (llm, requests):
        environment(monkeypatch, llm)
        with create_run(load_recipe(path), run_dir=tmp_path / "run") as run:
            assert run.evaluate_frozen()["reason"] == "evaluation_only"
        report = read_report(tmp_path / "run")
        assert len(requests) == 3
        assert report["evaluations"][0]["metrics"]["correct"] == 0.5
        assert report["evaluations"][0]["failure_scored"] == 1


def test_authentication_failure_remains_fatal(tmp_path, monkeypatch, direct_evaluation):
    path = recipe(tmp_path, count=2)
    with provider(failures=20, failure_status=401) as (llm, requests):
        environment(monkeypatch, llm)
        with create_run(load_recipe(path), run_dir=tmp_path / "run") as run:
            with pytest.raises(RuntimeError, match="evaluation facility failed"):
                run.evaluate_frozen()
        assert len(requests) == 1
        report = read_report(tmp_path / "run")
        assert report["selected_version"] is None
        assert report["evaluations"][0]["not_started"] == 1


def test_run_budget_still_stops_without_fake_completed_score(
    tmp_path, monkeypatch, direct_evaluation
):
    path = recipe(tmp_path, count=2)
    config = yaml.safe_load(path.read_text())
    config["loop"]["budget"] = {"token_limit": 0}
    path.write_text(yaml.safe_dump(config))
    with provider() as (llm, requests):
        environment(monkeypatch, llm)
        with create_run(load_recipe(path), run_dir=tmp_path / "run") as run:
            assert run.evaluate_frozen()["reason"] == "evaluation_incomplete"
        assert not requests
        report = read_report(tmp_path / "run")
        assert not report["evaluations"][0]["complete"]
        assert report["evaluations"][0]["coverage"] == 0


def test_http_content_filter_is_skipped_without_retry(tmp_path, monkeypatch, direct_evaluation):
    path = recipe(tmp_path, count=2)
    with provider(failures=1, failure_status=400, failure_code="content_filter") as (llm, requests):
        environment(monkeypatch, llm)
        with create_run(load_recipe(path), run_dir=tmp_path / "run") as run:
            assert run.evaluate_frozen()["reason"] == "evaluation_only"
        assert len(requests) == 2
        evaluation = read_report(tmp_path / "run")["evaluations"][0]
        assert evaluation["valid"] == 1 and evaluation["metrics"]["correct"] == 0.5
        assert evaluation["failures"][0]["cause"] == "filtered"


def test_evolution_rejects_failed_gate_and_still_audits(tmp_path, monkeypatch):
    path = recipe(tmp_path, count=2)
    config = yaml.safe_load(path.read_text())
    config["loop"]["max_attempts"] = 1
    path.write_text(yaml.safe_dump(config))
    candidate_prompt = "Use context and answer exactly."
    filtered = False
    requests = []

    def transform(response):
        nonlocal filtered
        request = requests[-1]
        messages = request["messages"]
        editing = any(t["function"]["name"] == "write_file" for t in request.get("tools", []))
        choice = response["choices"][0]
        if editing and not any(m["role"] == "tool" for m in messages):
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
                                    dict(path="prompts/system.md", content=candidate_prompt)
                                ),
                            ),
                        )
                    ],
                ),
            )
        elif (
            not request.get("tools")
            and not filtered
            and any(candidate_prompt in (m.get("content") or "") for m in messages)
        ):
            filtered = True
            choice["finish_reason"] = "content_filter"

    with provider(transform=transform) as (llm, recorded):
        requests = recorded
        environment(monkeypatch, llm)
        with create_run(load_recipe(path), run_dir=tmp_path / "run") as run:
            result = run.run()
            assert result["reason"] == "attempt_limit"
            audit = run.audit(result["selected_version"])
        report = read_report(tmp_path / "run")
        assert filtered and audit["complete"]
        event = report["attempts"][0]["terminal"]["event"]
        assert event["status"] == "rejected_gate" and "failed tasks" in event["reason"]
        assert result["selected_version"] == report["root_id"]
        child = next(
            e for e in report["evaluations"] if e["evaluation_id"] == "attempt-0:candidate-val"
        )
        assert child["complete"] and child["failure_scored"] == 1
