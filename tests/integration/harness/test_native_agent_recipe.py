# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Real POSIX Kernel + native miniagent processes, local HTTP only."""

import json

import pytest

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import load_recipe
from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder
from corsi.substrate.metering.llm_meter import UsageRecorder
from corsi.substrate.storage.archive import Archive
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from tests.support.harness import prepare
from tests.support.miniagent_http import provider


def test_native_agent_formal_promotion_and_resume(tmp_path, monkeypatch):
    requests = []

    def transform(response):
        request = requests[-1]
        messages = request["messages"]
        text = "\n".join(str(message.get("content", "")) for message in messages)
        can_edit = any(
            tool["function"]["name"] == "write_file" for tool in request.get("tools", [])
        )
        edited = any(message["role"] == "tool" for message in messages)
        choice = response["choices"][0]
        if can_edit and not edited:
            choice.update(
                finish_reason="tool_calls",
                message=dict(
                    role="assistant",
                    content=None,
                    tool_calls=[
                        dict(
                            id="edit-prompt",
                            type="function",
                            function=dict(
                                name="write_file",
                                arguments=json.dumps(
                                    dict(
                                        path="prompts/system.md",
                                        content="FORMAL_MARKER: follow the task's exact output format.",
                                    )
                                ),
                            ),
                        )
                    ],
                ),
            )
        elif "Analyze Train feedback" in text:
            choice["message"]["content"] = (
                "Strengthen exact task-format adherence in the system prompt."
            )
        elif "FORMAL_MARKER" in text:
            answers = [
                ("18 + 24", "42"),
                ("1.25 times 2", "2.5"),
                ("9 greater than 12", "false"),
                ("person's name is Lin", '{"name":"Lin"}'),
            ]
            choice["message"]["content"] = next(
                (answer for prompt, answer in answers if prompt in text), "done"
            )
        else:
            choice["message"]["content"] = "wrong"

    with provider(transform=transform) as (llm, recorded):
        requests = recorded
        monkeypatch.setenv("OPENAI_API_KEY", llm["api_key"])
        monkeypatch.setenv("OPENAI_BASE_URL", llm["base_url"])
        monkeypatch.setenv("MODEL_NAME", llm["model_name"])
        recipe = load_recipe(prepare(tmp_path / "prepared"))
        with create_run(recipe, run_dir=tmp_path / "run") as run:
            result = run.run()
            root = run.root_id
            assert result["reason"] == "attempt_limit"
            assert result["selected_version"] != root
            assert result["attempts"][0]["terminal"]["event"]["status"] == "promoted"
            assert result["usage"]["incomplete_usage"] == result["usage"]["unmetered"]
            assert result["usage"]["unmetered"] == 8
            assert run.audit(result["selected_version"])["reason"] == "no_test_tasks"
        count = len(requests)
        with resume_run(tmp_path / "run") as run:
            assert run.run() == result
        assert len(requests) == count
    store = SnapshotStore(tmp_path / "run", FileRules(lambda _: True, "test"))
    parent, child = store.load(root), store.load(result["selected_version"])
    assert [path for path in parent.files if parent.files[path] != child.files[path]] == [
        "prompts/system.md"
    ]
    archive = Archive(tmp_path / "run", result["run_id"], snapshots={result["run_id"]: store})
    facts = UsageRecorder(archive).facts()
    assert {fact["context"]["purpose"] for fact in facts} == {
        "target_usage",
        "worker_usage",
        "grading_usage",
    }
    workers = [fact for fact in facts if fact["context"]["purpose"] == "worker_usage"]
    assert {fact["context"]["stage"] for fact in workers} == {"diagnose", "optimize"}
    assert all(fact["granularity"] == "aggregate" for fact in workers)
    assert len({fact["call_id"] for fact in facts}) == len(facts)
    worker_requests = [
        request
        for request in requests
        if "Analyze Train feedback" in str(request["messages"])
        or any(tool["function"]["name"] == "write_file" for tool in request.get("tools", []))
    ]
    assert worker_requests
    assert all(
        "9 greater than 12" not in str(request["messages"])
        and "person's name is Lin" not in str(request["messages"])
        for request in worker_requests
    )


@pytest.mark.parametrize("fault", ["unknown", "missing"])
def test_native_target_unknown_usage_never_promotes(tmp_path, monkeypatch, fault):
    def transform(response):
        if fault == "missing":
            response.pop("usage")
        else:
            response["usage"]["total_tokens"] += 1

    with provider(transform=transform) as (llm, requests):
        for key, value in (
            ("OPENAI_API_KEY", llm["api_key"]),
            ("OPENAI_BASE_URL", llm["base_url"]),
            ("MODEL_NAME", llm["model_name"]),
        ):
            monkeypatch.setenv(key, value)
        with create_run(
            load_recipe(prepare(tmp_path / "prepared")), run_dir=tmp_path / "run"
        ) as run:
            run_id = run.run_id
            with pytest.raises(RuntimeError, match="Shared evaluation facility failed"):
                run.run()
    store = SnapshotStore(tmp_path / "run", FileRules(lambda _: True, "test"))
    archive = Archive(tmp_path / "run", run_id, snapshots={run_id: store})
    assert not archive.query(kind="attempt_started")
    assert any(not fact["usage"]["complete"] for fact in UsageRecorder(archive).facts())
    assert not EvaluationRecorder(archive).load("baseline")[-1]["report"]["complete"]


def test_native_worker_unknown_usage_never_creates_candidate(tmp_path, monkeypatch):
    requests = []

    def transform(response):
        if "Analyze Train feedback" in str(requests[-1]["messages"]):
            response.pop("usage")

    with provider(transform=transform) as (llm, recorded):
        requests = recorded
        for key, value in (
            ("OPENAI_API_KEY", llm["api_key"]),
            ("OPENAI_BASE_URL", llm["base_url"]),
            ("MODEL_NAME", llm["model_name"]),
        ):
            monkeypatch.setenv(key, value)
        with create_run(
            load_recipe(prepare(tmp_path / "prepared")), run_dir=tmp_path / "run"
        ) as run:
            result = run.run()
            assert result["selected_version"] == run.root_id
            event = result["attempts"][0]["terminal"]["event"]
            assert event["status"] == "failed" and event["stage"] == "diagnose"
            assert "candidate" not in event
            assert result["usage"]["incomplete_usage"] - result["usage"]["unmetered"] == 1
