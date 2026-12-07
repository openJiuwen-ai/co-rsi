# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Public Worker selection, trusted Task workspace and Scope writeback."""

import asyncio
import base64
from pathlib import Path

import pytest
import yaml

from corsi.adapters.shared import backends
from corsi.adapters.shared.task_entry import prepare_task
from corsi.adapters.workers import jiuwenswarm as container_entry
from corsi.adapters.workers.client import AgentClient
from corsi.adapters.workers.jiuwenswarm import JiuwenSwarmBrokerWorker
from corsi.adapters.workers.workspace.staging import ScopeSpec
from corsi.substrate.metering.external_usage import UsageStats
from tests.unit_tests.agents.jiuwenswarm.broker_payload import llm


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
    config.update(container_image="fixture:jiuwen", model_only_network=True,
        trusted_model_gateway=True)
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

    async def run_task(adapter, harness, prompt, stage):
        observed.append(Path(stage))
        assert harness != stage
        assert yaml.safe_load((harness / "agent.yaml").read_text()) == {
            "mode": "agent.work.normal",
            "tools": ["read_file", "write_file"],
            "skills": [],
        }
        assert (stage / "agent.yaml").read_bytes() == b"untrusted candidate config"
        (stage / "new.txt").write_text("edited")
        return "done", [], UsageStats(), None

    monkeypatch.setattr(native.JiuwenSwarmAdapter, "arun_task", run_task)
    payload = dict(config=llm(), worker_operation="edit", question="change", max_turns=3,
                   files={"agent.yaml": base64.b64encode(b"untrusted candidate config").decode()})
    with prepare_task(payload, export_root=tmp_path, temporary_root=tmp_path) as task:
        options, question, resources, working, private, _ = task
        assert resources == working == tmp_path / "workspace"
        result = container_entry.execute_worker(
            options, question, working, dict(source_dir="fixed", python_executable="fixed-python"),
            30,
        )
    assert private is None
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


@pytest.mark.parametrize(
    "field,value",
    [("prompt_profile", "qa_text_v1"), ("prompt_profile_identity", {"profile": "qa_text_v1"})],
)
def test_target_profile_never_becomes_a_worker_option(tmp_path, field, value):
    with pytest.raises(ValueError, match="Worker option|trusted native profile"):
        AgentClient.normalize_config(
            dict(backend="jiuwenswarm", **{field: value}), base_dir=tmp_path
        )
