# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Runner ownership and scoring handoff, with no network or external AppWorld."""

import asyncio
import json
import selectors
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from corsi.adapters.benchmarks.pinned_data import digest
from corsi.agents.appworld import runner
from corsi.agents.liteagent.runner import LiteAgentAdapter
from corsi.substrate.metering.external_usage import UsageStats
from corsi.substrate.process.supervision import ExecutionUncertain


class MemoryLoop(asyncio.SelectorEventLoop):
    """Only schedule in-memory futures: all process/HTTP boundaries below are substitutes.

    Windows implements socketpair with a TCP connection, which is unavailable
    in the development sandbox even for an otherwise network-free async test.
    """

    def _make_self_pipe(self):
        pass

    def _close_self_pipe(self):
        pass

    def _write_to_self(self):
        pass


class MemorySelector(selectors.SelectSelector):
    def select(self, timeout=None):
        assert not self.get_map(), "This fixture must not hide real network I/O"
        time.sleep(timeout or 0)
        return []


@pytest.mark.parametrize("mode", ["success", "no_final_text", "model_error", "score_error", "cancel", "uncertain"])
def test_runner_closes_world_before_cleaning_and_keeps_settled_usage(tmp_path, monkeypatch, mode):
    async def scenario():
        done, entered = asyncio.Event(), asyncio.Event()
        processes = []
        usage = UsageStats(prompt_tokens=4, completion_tokens=2, total_tokens=6, llm_calls=1)

        class Process:
            process = SimpleNamespace(returncode=0)
            state = dict(scope_closed=False)

            async def execute(self, command, payload, **options):
                self.request = json.loads(payload)
                processes.append(self)
                options["on_stdout"](b'{"endpoint":"http://127.0.0.1:1234"}\n')
                try:
                    await done.wait()
                finally:
                    if mode == "uncertain":
                        raise ExecutionUncertain("fixture cannot confirm termination")
                    self.state = dict(scope_closed=True)

        class Client:
            def __init__(self, **options):
                assert options["trust_env"] is False

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                pass

            async def post(self, url, **options):
                assert url.endswith("/finish") and options["json"] == {}
                request = processes[0].request
                assert options["headers"]["Authorization"] == "Bearer " + request["control_token"]
                if mode == "score_error":
                    raise ValueError("fixture scoring failure")
                (Path(request["root"]) / "state.tar.gz").write_bytes(b"state")
                done.set()
                return SimpleNamespace(
                    raise_for_status=lambda: None,
                    json=lambda: dict(
                        state_archive="state.tar.gz",
                        sha256=digest(b"state"),
                    ),
                )

        async def model(self, source, prompt, working, ctx):
            config = json.loads((Path(working) / ".appworld-session.json").read_text())
            assert config["token"] == processes[0].request["execute_token"]
            assert config["token"] != processes[0].request["control_token"]
            assert "control_token" not in config
            entered.set()
            if mode == "cancel":
                await asyncio.Event().wait()
            error = {
                "no_final_text": "llm_error: model returned no final answer text",
                "model_error": "llm_error: provider unavailable",
            }.get(mode)
            return "model-supplied score must be ignored", [], usage, error

        monkeypatch.setattr(runner, "ProcessRun", Process)
        monkeypatch.setattr(runner.httpx, "AsyncClient", Client)
        monkeypatch.setattr(LiteAgentAdapter, "run_host", model)
        adapter = runner.AppWorldAdapter(
            dict(model_name="fixture", max_tokens=128), appworld_python=sys.executable, timeout=10
        )
        context = dict(
            run_id="fixture",
            appworld=dict(
                identity=dict(task_id="aaa_1"), directory=str(tmp_path), bundles=[], seed=42, conditions_id="condition"
            ),
        )
        call = asyncio.create_task(adapter.run_host(tmp_path, "Task", tmp_path, context))
        if mode == "cancel":
            await entered.wait()
            call.cancel()
            with pytest.raises(asyncio.CancelledError):
                await call
        elif mode == "uncertain":
            with pytest.raises(ExecutionUncertain):
                await call
        else:
            answer, _, recorded_usage, error = await call
            assert recorded_usage is usage
            if mode in ("success", "no_final_text"):
                assert error is None
                assert json.loads(answer)["state"]["sha256"] == digest(b"state")
                assert "model-supplied score" not in answer
            elif mode == "model_error":
                assert error == "llm_error: provider unavailable"
                assert not (tmp_path / "target-outputs").exists()
            else:
                assert answer == "" and error.startswith("AppWorldInfrastructureError:")
        root = Path(processes[0].request["root"])
        assert root.exists() is (mode == "uncertain")
        if mode != "uncertain":
            assert processes[0].state["scope_closed"] is True

    with asyncio.Runner(loop_factory=lambda: MemoryLoop(selector=MemorySelector())) as scheduler:
        scheduler.run(scenario())
