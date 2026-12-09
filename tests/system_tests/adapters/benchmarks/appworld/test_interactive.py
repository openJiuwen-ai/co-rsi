# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Selected snapshots interact through real child processes, tools, gateway and grading."""

import asyncio
import json
import sys
from pathlib import Path

import pytest

from adapters.benchmarks.appworld import session
from adapters.benchmarks.appworld.benchmark import AppWorldBenchmark
from adapters.targets.appworld import AppWorldTarget
from corsi.agents.appworld import materialize_benchmark
from corsi.agents.appworld import runner as world_runner
from corsi.agents.liteagent.runner import LiteAgentAdapter
from corsi.contracts.benchmark import Task
from corsi.substrate.preparation import PreparationContext, ScoringContext
from corsi.substrate.process.supervision import ProcessRun, process_alive
from corsi.substrate.storage.snapshot_store import FileRules, FileState, SnapshotStore, build_snapshot
from tests.support.liteagent_http import provider
from tests.support.paths import PROJECT
from tests.unit_tests.adapters.benchmarks.appworld.test_appworld import prepared_data

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="AppWorld runtime requires POSIX signals")


def test_actual_agent_tool_state_receipt_and_fresh_world_per_snapshot(tmp_path, monkeypatch):
    # Substitute external AppWorld only. The shipped candidate runtime, tool,
    # HTTP transport, metering, process supervisor and evidence storage run normally.
    monkeypatch.setattr(session, "__file__", str(PROJECT / "tests/support/appworld_runtime.py"))
    processes = []

    class ObservedProcess(ProcessRun):
        def __init__(self):
            super().__init__()
            processes.append(self)

    monkeypatch.setattr(world_runner, "ProcessRun", ObservedProcess)
    _, manifest = prepared_data(tmp_path)
    directory = tmp_path / "run"
    prepared = AppWorldBenchmark.prepare(
        dict(manifest=str(manifest), appworld_python=sys.executable), PreparationContext(directory, "run", "p", None)
    )
    task = Task(**next(task for task in prepared["tasks"] if task["split"] == "train"))
    source = materialize_benchmark(tmp_path / "candidate")
    (source / "prompts/system.md").write_text("FIRST-SNAPSHOT")
    store = SnapshotStore(directory, FileRules(lambda _: True, "test"))
    first = build_snapshot(
        {
            path.relative_to(source).as_posix(): FileState(path.read_bytes())
            for path in source.rglob("*")
            if path.is_file()
        }
    )
    store.save(first)
    second = build_snapshot(dict(first.files, **{"prompts/system.md": FileState(b"SECOND-SNAPSHOT")}), parent=first)
    store.save(second)
    observed_tools, beginnings = [], []

    def reply(response):
        request = requests[-1]
        messages = request["messages"]
        results = [m["content"] for m in messages if m["role"] == "tool"]
        observed_tools.append([tool["function"]["name"] for tool in request.get("tools", [])])
        marker = "FIRST-SNAPSHOT" if "FIRST-SNAPSHOT" in json.dumps(messages) else "SECOND-SNAPSHOT"
        if not results:
            beginnings.append(marker)
            code = "print(counter)"
        elif len(results) == 1:
            assert results[0].strip() == "0", "Each snapshot must start from its own initial world"
            code = "counter = 2; print(counter)" if marker == "FIRST-SNAPSHOT" else "counter = 1; print(counter)"
        else:
            return
        response["choices"][0].update(
            message=dict(
                role="assistant",
                content=None,
                tool_calls=[
                    dict(
                        id=f"tool-{len(results)}",
                        type="function",
                        function=dict(name="appworld_execute", arguments=json.dumps(dict(code=code))),
                    )
                ],
            ),
            finish_reason="tool_calls",
        )

    with provider(transform=reply) as (llm, requests):
        for key, value in {
            "OPENAI_API_KEY": llm["api_key"],
            "OPENAI_BASE_URL": llm["base_url"],
            "MODEL_NAME": llm["model_name"],
        }.items():
            monkeypatch.setenv(key, value)
        target = AppWorldTarget.from_runtime(
            dict(backend="appworld", appworld_python=sys.executable, max_turns=3, timeout=60, max_tokens=128),
            dict(directory=directory, run_id="run", conditions=prepared["conditions"]["execution"]),
        )
        context = ScoringContext(prepared, {}, directory=directory, run_id="run", root_id=first.root_id)
        grader = AppWorldBenchmark.create(prepared, context)
        monkeypatch.setenv("CORSI_EXECUTION_ID", "appworld-test")
        values = []
        for snapshot in (first, second):
            monkeypatch.setenv("CORSI_EXECUTION_ID", "appworld-test-" + snapshot.snapshot_id)
            result = target.execute(snapshot.snapshot_id, task, timeout=60)
            assert result["token_usage"]["complete"] is True
            assert result["token_usage"]["call_count"] == 3
            assert result["token_usage"]["usage"] == dict(input_tokens=12, output_tokens=6)
            execution = dict(
                result,
                payload=result["output"],
                snapshot_id=snapshot.snapshot_id,
                task_id=task.task_id,
                content_id=task.content_id,
                repetition=0,
            )
            values.append(grader.grade(task, execution, timeout=10)["scores"]["task_goal_completion"])
    assert values == [1, 0]
    assert beginnings == ["FIRST-SNAPSHOT", "SECOND-SNAPSHOT"]
    assert observed_tools and any(tools == ["appworld_execute"] for tools in observed_tools)
    assert all(set(tools) <= {"appworld_execute"} for tools in observed_tools)
    assert len(processes) == 2
    for process in processes:
        assert process.state["scope_closed"] is True
        assert not process_alive(process.process.pid)


def test_cancel_confirms_process_exit_before_removing_private_world(tmp_path, monkeypatch):
    monkeypatch.setattr(session, "__file__", str(PROJECT / "tests/support/appworld_runtime.py"))
    processes = []

    class ObservedProcess(ProcessRun):
        async def execute(self, command, payload, **kwargs):
            self.request = json.loads(payload)
            processes.append(self)
            return await super().execute(command, payload, **kwargs)

    monkeypatch.setattr(world_runner, "ProcessRun", ObservedProcess)

    async def scenario():
        entered = asyncio.Event()

        async def wait_for_cancel(self, source, prompt, working, ctx):
            entered.set()
            await asyncio.Event().wait()

        monkeypatch.setattr(LiteAgentAdapter, "run_host", wait_for_cancel)
        adapter = world_runner.AppWorldAdapter(
            dict(model_name="fixture", api_key="fixture", base_url="https://example.invalid/v1", max_tokens=128),
            appworld_python=sys.executable,
            timeout=30,
        )
        context = dict(appworld=dict(bundles=[], identity=dict(task_id="aaa_1"), seed=42, conditions_id="fixture"))
        task = asyncio.create_task(adapter.run_host(tmp_path, "Operate apps", tmp_path, context))
        try:
            await asyncio.wait_for(entered.wait(), 15)
            assert process_alive(processes[0].process.pid)
            root = Path(processes[0].request["root"])
            assert root.is_dir()
        finally:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        assert processes[0].state["scope_closed"] is True
        assert not process_alive(processes[0].process.pid)
        assert not root.exists()

    asyncio.run(scenario())
