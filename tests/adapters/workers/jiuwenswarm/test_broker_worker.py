# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Public Worker selection, trusted Task workspace and Scope writeback."""

import asyncio
from pathlib import Path

import pytest

from corsi.adapters.shared import backends
from corsi.adapters.workers.jiuwenswarm import JiuwenSwarmBrokerWorker
from corsi.adapters.workers.client import AgentClient
from corsi.adapters.workers.workspace.staging import ScopeSpec
from corsi.agents.jiuwenswarm import container_entry
from corsi.substrate.metering.external_usage import UsageStats
from tests.support.jiuwenswarm_broker_fixtures import llm


def test_factory_defaults_to_container_and_honors_explicit_process(monkeypatch):
    references = []

    def resolve(reference):
        references.append(reference)
        return lambda model, **options: options

    monkeypatch.setattr(backends, "resolve", resolve)
    for execution in (None, "process", "broker"):
        result = backends.create_worker(llm(), "jiuwenswarm", worker_execution=execution)
        assert "worker_execution" not in result
    assert references == [
        "corsi.adapters.workers.jiuwenswarm:JiuwenSwarmBrokerWorker",
        "corsi.adapters.workers.jiuwenswarm:JiuwenSwarmWorker",
        "corsi.adapters.workers.jiuwenswarm:JiuwenSwarmBrokerWorker",
    ]


def test_frozen_broker_configuration_requires_image_and_native_profile(tmp_path):
    config = dict(backend="jiuwenswarm", worker_execution="broker")
    with pytest.raises(ValueError, match="container_image"):
        AgentClient.normalize_config(config, base_dir=tmp_path)
    config.update(container_image="fixture:jiuwen", model_only_network=True, trusted_model_gateway=True)
    normalized = AgentClient.normalize_config(config, base_dir=tmp_path)
    assert normalized["worker_execution"] == "broker"
    assert normalized["source_dir"] is None and normalized["python_executable"] is None
    with pytest.raises(ValueError, match="trusted native profile"):
        JiuwenSwarmBrokerWorker(llm(), prompt_profile="qa_text_v1")


@pytest.mark.parametrize("outside", [False, True])
def test_broker_edits_verify_scope_before_writeback(tmp_path, monkeypatch, outside):
    from corsi.adapters.workers import container

    root = tmp_path / "checkout"
    root.mkdir()
    (root / "prompt.txt").write_text("before")
    (root / "readonly.txt").write_text("fixed")

    async def run_task(adapter, stage, prompt, context, *, worker_operation, worker_scope):
        assert worker_operation == "edit"
        (stage / "prompt.txt").write_text("after")
        (stage / ("readonly.txt" if outside else "new.txt")).write_text("new")
        return "edited", [], UsageStats(), None

    monkeypatch.setattr(container, "run_task", run_task)
    worker = JiuwenSwarmBrokerWorker(llm(), container_image="fixture:jiuwen",
                                   model_only_network=True, trusted_model_gateway=True)
    scope = ScopeSpec(["prompt.txt", "new.txt"], ["readonly.txt"], [])
    if outside:
        with pytest.raises(ValueError, match="outside editable scope"):
            asyncio.run(worker.aedit(root, "edit", scope))
        assert (root / "prompt.txt").read_text() == "before"
    else:
        assert asyncio.run(worker.aedit(root, "edit", scope)) == ["new.txt", "prompt.txt"]
        assert (root / "prompt.txt").read_text() == "after"
        assert (root / "new.txt").read_text() == "new"
    assert (root / "readonly.txt").read_text() == "fixed"


def test_task_uses_trusted_template_not_candidate_agent(tmp_path, monkeypatch):
    from corsi.adapters.workers import jiuwenswarm as native

    observed = []

    class Worker:
        def __init__(self, model, **options):
            self.records = [dict(steps=[], usage=UsageStats(), error=None)]

        async def _invoke(self, prompt, stage):
            observed.append(Path(stage))
            assert (stage / "agent.yaml").read_bytes() == b"untrusted candidate config"
            (stage / "new.txt").write_text("edited")
            return "done"

    monkeypatch.setattr(native, "JiuwenSwarmWorker", Worker)
    # Keep the real Task workspace selection, redirecting only its filesystem root.
    monkeypatch.setattr(container_entry, "Path", lambda path: tmp_path / "workspace")
    result = container_entry.execute_worker(
        dict(config=llm(), worker_operation="edit", question="change", max_turns=3),
        {"agent.yaml": b"untrusted candidate config"},
        dict(source_dir="fixed", python_executable="fixed-python"),
        __import__("time").time() + 30,
    )
    assert result["output"] == "done" and observed == [tmp_path / "workspace"]
    assert (observed[0] / "new.txt").read_text() == "edited"


@pytest.mark.parametrize("failure", ["cancel", "timeout", "reported"])
def test_broker_failure_or_cancellation_never_writes_back(tmp_path, monkeypatch, failure):
    from corsi.adapters.workers import container

    (tmp_path / "editable.txt").write_text("before")

    async def run_task(adapter, stage, *args, **kwargs):
        (stage / "editable.txt").write_text("uncommitted")
        if failure == "cancel":
            raise asyncio.CancelledError()
        if failure == "timeout":
            raise TimeoutError("expired")
        return "failed", [], UsageStats(), "gateway rejected execution"

    monkeypatch.setattr(container, "run_task", run_task)
    worker = JiuwenSwarmBrokerWorker(llm(), container_image="fixture:jiuwen",
                                    model_only_network=True, trusted_model_gateway=True)
    expected = asyncio.CancelledError if failure == "cancel" else RuntimeError
    with pytest.raises(expected):
        asyncio.run(worker.aedit(tmp_path, "edit", ScopeSpec(["editable.txt"], [], [])))
    assert (tmp_path / "editable.txt").read_text() == "before"
    assert not worker.records[-1]["committed"]
    assert not worker.records[-1]["written_paths"]
