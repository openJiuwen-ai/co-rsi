# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Jiuwen Task payload, native entry and trusted Broker policy without models."""

import base64
import json
import tempfile
import time
from pathlib import Path

import pytest
import yaml

from corsi.agents.jiuwenswarm import container_entry as entry
from corsi.agents.jiuwenswarm import materialize_smoke
from corsi.agents.jiuwenswarm import runner as native
from corsi.substrate.metering.external_usage import UsageStats
from tests.support.jiuwenswarm_broker_fixtures import llm, task_payload


@pytest.fixture
def candidate(tmp_path):
    root = tmp_path / "candidate"
    materialize_smoke(root)
    return root


def test_container_entry_projects_only_native_model_fields_and_fixed_environment(
    candidate, tmp_path, monkeypatch
):
    observed = {}
    deadline = time.time() + 30
    metadata = dict(
        ready=True,
        source_dir="/fixed/sources/jiuwenswarm",
        python_executable="/fixed/venv/bin/python",
    )

    def environment(value):
        observed["deadline"] = value
        return metadata

    class Adapter:
        def __init__(self, config, **options):
            observed.update(config=config, options=options)

        def run_task(self, source, question, working, ctx):
            observed.update(
                question=question, ctx=ctx, source=(source / "prompts/system.md").read_bytes()
            )
            return "42", [], UsageStats(), None

    original_path, original_temporary = Path, tempfile.TemporaryDirectory
    monkeypatch.setattr(entry, "checked_environment", environment)
    monkeypatch.setattr(
        entry, "TemporaryDirectory", lambda **kwargs: original_temporary(dir=tmp_path)
    )
    monkeypatch.setattr(
        entry, "Path", lambda value: tmp_path / "work" if value == "/task" else original_path(value)
    )
    monkeypatch.setattr(native, "JiuwenSwarmAdapter", Adapter)
    task = dict(
        task_payload(),
        files={
            path.relative_to(candidate).as_posix(): base64.b64encode(path.read_bytes()).decode()
            for path in candidate.rglob("*")
            if path.is_file()
        },
        question="Public context",
        config=dict(
            llm(),
            api_key="task-local-placeholder",
            base_url="http://model-egress:8080/v1",
            reasoning_effort="high",
        ),
        deadline=deadline,
        timeout=30,
        enable_file_tools=False,
    )
    result = entry.execute(task)
    assert result["output"] == "42" and result["error"] is None
    assert set(observed["config"]) == {"api_key", "base_url", "model_name", "max_tokens"}
    assert (
        observed["options"]["source_dir"] == metadata["source_dir"]
        and observed["options"]["allowed_tools"] == ()
    )
    assert observed["options"]["python_executable"] == metadata["python_executable"]
    assert observed["ctx"]["deadline"] == observed["deadline"] == deadline


def test_preflight_consumes_the_process_deadline(candidate, tmp_path, monkeypatch):
    source = tmp_path / "upstream"
    (source / "jiuwenswarm/resources").mkdir(parents=True)
    template = dict(
        rsi={},
        symphony=dict(evolution=dict(flow={})),
        react=dict(evolution={}, ttse={}),
        memory={},
        task_memory={},
        modes=dict(agent=dict(memory={})),
        auto_recap={},
    )
    (source / "jiuwenswarm/resources/config.yaml").write_text(yaml.safe_dump(template))
    clock, observed = [100.0], []
    monkeypatch.setattr(native, "perf_counter", lambda: clock[0])

    async def verify(*args, **kwargs):
        clock[0] += 3

    class Run:
        cleanup_error = None
        process = None
        state = {}
        stdout, stderr = b"", b""

        async def execute(self, command, payload, **options):
            observed.append((json.loads(payload), options))
            raise RuntimeError("captured remaining deadline")

    monkeypatch.setattr(native, "verify_source", verify)
    monkeypatch.setattr(native, "ProcessRun", Run)
    working = tmp_path / "working"
    working.mkdir()
    _, _, _, error = native.JiuwenSwarmAdapter(llm(), source_dir=source, timeout=10).run_task(
        candidate, "Question", working
    )
    assert "captured remaining deadline" in error
    assert observed[0][1]["timeout"] == 4
    assert 0 < observed[0][0]["timeout_seconds"] <= 4
