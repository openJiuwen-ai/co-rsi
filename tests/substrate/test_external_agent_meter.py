# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Aggregate external calls, bound attribution and interrupted-call recovery."""

import asyncio
import hashlib
from dataclasses import asdict
from types import SimpleNamespace

from corsi.contracts.interfaces import DiagnoseContext
from corsi.contracts.models import ScopeView
from corsi.kernel.execution.supervisor import ProcessExecutor, publish
from corsi.kernel.execution.worker_model import collect_usage
from corsi.substrate.metering.external_agent_meter import BoundExternalAgent
from corsi.substrate.metering.llm_meter import CallContext, UsageMeter, UsageRecorder
from corsi.substrate.storage.archive import Archive
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore


def configuration():
    return dict(
        context=asdict(CallContext("test-run", "worker_usage", "optimize", scope_id="execution")),
        model=dict(provider="test", model_name="test-model"),
        meter={},
        facts=[],
    )


def test_external_usage_failure_and_idempotent_collection(tmp_path):
    async def invoke(**kwargs):
        return dict(
            agent_usage=dict(
                usage=dict(input_tokens=4, output_tokens=2),
                complete=False,
                call_count=2,
                model="observed-model",
            )
        )

    directory = tmp_path / "executions" / "one"
    directory.mkdir(parents=True)
    wrapped = BoundExternalAgent(directory, configuration(), SimpleNamespace(invoke=invoke))
    asyncio.run(wrapped.invoke(operation="edit"))
    store = SnapshotStore(tmp_path, FileRules(lambda _: True, "test"))
    archive = Archive(tmp_path, "test-run", snapshots={"test-run": store})
    meter = UsageMeter("test-run", UsageRecorder(archive))
    executor = SimpleNamespace(directory=directory.parent)
    collect_usage(executor, archive, meter)
    first = meter.summary()
    collect_usage(executor, archive, meter)
    assert meter.summary() == first
    assert first["known_tokens"] == 6 and first["incomplete_usage"] == 1
    assert first["known_calls"] == 2
    fact = UsageRecorder(archive).facts()[0]
    assert fact["context"]["purpose"] == "worker_usage" and fact["scope_id"] == "execution"
    assert fact["model"] == "observed-model"


def test_terminated_call_receipt_records_unknown_usage_once(tmp_path):
    store = SnapshotStore(tmp_path, FileRules(lambda _: True, "test"))
    archive = Archive(tmp_path, "test-run", snapshots={"test-run": store})
    meter = UsageMeter("test-run", UsageRecorder(archive))
    directory = tmp_path / "executions"
    call_id = "interrupted-call"
    token = hashlib.sha256(call_id.encode()).hexdigest()
    path = directory / "one" / "usage-starts" / f"{token}.json"
    path.parent.mkdir(parents=True)
    publish(
        path,
        dict(call_id=call_id, context=configuration()["context"], provider="test", model="model"),
    )
    executor = SimpleNamespace(directory=directory)
    collect_usage(executor, archive, meter)
    collect_usage(executor, archive, meter)
    assert meter.summary()["incomplete_usage"] == 1
    assert meter.summary()["unknown_call_counts"] == 1
    assert len(UsageRecorder(archive).facts()) == 1


def test_supervised_hard_timeout_keeps_unknown_worker_receipt(tmp_path):
    config = configuration()
    config["model"]["client"] = dict(module="tests.support.external_agent", name="HangingAgent")
    executor = ProcessExecutor(tmp_path / "executions")
    result = executor.execute(
        "interrupted-worker",
        dict(module="library.operators.diagnose.native_agent", name="NativeDiagnose"),
        "diagnose",
        [
            ScopeView("parent", {}),
            dict(snapshot_id="parent", split="train", metrics={}, items=[]),
            DiagnoseContext(call_id="attempt", config={}),
        ],
        timeout=2,
        model=config,
    )
    assert result["status"] != "completed"
    assert list(executor.directory.glob("*/usage-starts/*.json"))
    store = SnapshotStore(tmp_path, FileRules(lambda _: True, "test"))
    archive = Archive(tmp_path, "test-run", snapshots={"test-run": store})
    meter = UsageMeter("test-run", UsageRecorder(archive))
    collect_usage(executor, archive, meter)
    assert meter.summary()["incomplete_usage"] == 1
    executor.reconcile()


def test_required_target_failure_records_unknown_usage():
    from corsi.substrate.evaluation.evaluator import AdapterError
    from tests.support.evaluation import run, setup

    evaluator, target, _, _ = setup()
    target.requires_usage = True

    def failed(*args, **kwargs):
        raise AdapterError("Execution killed", fatal=True)

    target.execute = failed
    facts = []
    evaluator.usage_meter = UsageMeter("run", facts.append)
    report = run(evaluator)
    assert not report["complete"]
    assert len(facts) == 1 and not facts[0]["usage"]["complete"]
    assert facts[0]["call_count"] is None


def test_outer_timeout_reaps_detached_native_agent_group(tmp_path):
    from pathlib import Path

    config = configuration()
    pid_file = tmp_path / "agent.pid"
    config["model"]["client"] = dict(
        module="tests.support.external_agent",
        name="ProcessAgent",
        config=dict(pid_file=str(pid_file)),
    )
    executor = ProcessExecutor(tmp_path / "executions")
    result = executor.execute(
        "outer-timeout",
        dict(module="library.operators.diagnose.native_agent", name="NativeDiagnose"),
        "diagnose",
        [
            ScopeView("parent", {}),
            dict(snapshot_id="parent", split="train", metrics={}, items=[]),
            DiagnoseContext(call_id="attempt", config={}),
        ],
        timeout=3,
        model=config,
    )
    assert result["status"] != "completed" and pid_file.exists()
    stat = Path("/proc") / pid_file.read_text() / "stat"
    assert not stat.exists() or stat.read_text().split(") ", 1)[1].startswith("Z")
    executor.reconcile()


def test_unknown_usage_does_not_block_next_external_call(tmp_path):
    calls = []

    async def invoke(**kwargs):
        calls.append(kwargs)
        return {"output": "done"}

    wrapped = BoundExternalAgent(tmp_path, configuration(), SimpleNamespace(invoke=invoke))
    asyncio.run(wrapped.invoke(operation="first"))
    asyncio.run(wrapped.invoke(operation="second"))
    assert len(calls) == 2
    assert wrapped.meter.summary()["incomplete_usage"] == 2
