# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Real OS process-tree tests with synthetic child programs, no Agent/API claims."""

import asyncio
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pytest

from corsi.substrate.process.supervision import ProcessRun, process_alive
from tests.support.paths import PROJECT

FIXTURE = (PROJECT / "tests/fixtures") / "jiuwen_fault_process.py"


class ProcessTests(unittest.IsolatedAsyncioTestCase):
    async def test_repeated_cancel_during_spawn_keeps_child_owned(self):
        original = asyncio.create_subprocess_exec
        spawned, release = asyncio.Event(), asyncio.Event()

        async def delayed(*args, **kwargs):
            process = await original(*args, **kwargs)
            spawned.set()
            await release.wait()
            return process

        with tempfile.TemporaryDirectory() as directory:
            run = ProcessRun()
            with patch("asyncio.create_subprocess_exec", new=delayed):
                task = asyncio.create_task(
                    run.execute(
                        [sys.executable, str(FIXTURE)],
                        b"{}",
                        cwd=directory,
                        env=os.environ.copy(),
                        timeout=5,
                    )
                )
                try:
                    await asyncio.wait_for(spawned.wait(), 5)
                    for _ in range(3):
                        task.cancel()
                        await asyncio.sleep(0)
                    self.assertFalse(task.done())
                finally:
                    release.set()
                    with self.assertRaises(asyncio.CancelledError):
                        await asyncio.wait_for(task, 10)
            await self.assert_dead([run.process.pid])
            self.assertTrue(run.state["scope_closed"])

    async def test_repeated_cancel_waits_for_cleanup_and_descendant_reaping(self):
        original = ProcessRun._cleanup
        entered, release, finished = asyncio.Event(), asyncio.Event(), asyncio.Event()

        async def delayed(run):
            entered.set()
            await release.wait()
            await original(run)
            finished.set()

        with tempfile.TemporaryDirectory() as directory:
            pid_file = Path(directory) / "pids.json"
            run = ProcessRun()
            with patch.object(ProcessRun, "_cleanup", delayed):
                task = asyncio.create_task(
                    run.execute(
                        [sys.executable, str(FIXTURE)],
                        json.dumps({"mode": "hang_tree", "pid_file": str(pid_file)}).encode(),
                        cwd=directory,
                        env=os.environ.copy(),
                        timeout=10,
                    )
                )
                try:
                    for _ in range(300):
                        if pid_file.exists():
                            break
                        await asyncio.sleep(0.01)
                    self.assertTrue(pid_file.exists())
                    task.cancel()
                    await asyncio.wait_for(entered.wait(), 5)
                    for _ in range(3):
                        task.cancel()
                        await asyncio.sleep(0)
                    self.assertFalse(task.done(), "Caller returned before cleanup completed")
                finally:
                    release.set()
                    with self.assertRaises(asyncio.CancelledError):
                        await asyncio.wait_for(task, 10)
            self.assertTrue(finished.is_set())
            await self.assert_dead(list(json.loads(pid_file.read_text()).values()))
            self.assertTrue(run.state["scope_closed"])

    async def test_cancel_during_spawn_does_not_lose_child(self):
        original = asyncio.create_subprocess_exec
        spawned, release = asyncio.Event(), asyncio.Event()

        async def delayed(*args, **kwargs):
            process = await original(*args, **kwargs)
            spawned.set()
            await release.wait()
            return process

        with tempfile.TemporaryDirectory() as directory:
            run = ProcessRun()
            with patch("asyncio.create_subprocess_exec", new=delayed):
                task = asyncio.create_task(
                    run.execute(
                        [sys.executable, str(FIXTURE)],
                        json.dumps(
                            {"mode": "hang_tree", "pid_file": str(Path(directory) / "unused.json")}
                        ).encode(),
                        cwd=directory,
                        env=os.environ.copy(),
                        timeout=5,
                    )
                )
                await asyncio.wait_for(spawned.wait(), 3)
                task.cancel()
                release.set()
                with self.assertRaises(asyncio.CancelledError):
                    await task
            await self.assert_dead([run.process.pid])
            self.assertTrue(run.state["scope_closed"])
            self.assertFalse((Path(directory) / "unused.json").exists())

    async def test_job_assignment_failure_stops_before_request(self):
        with tempfile.TemporaryDirectory() as directory:
            run = ProcessRun()
            with patch(
                "corsi.substrate.process.supervision._Scope.attach",
                side_effect=RuntimeError("injected assignment failure"),
            ):
                with self.assertRaisesRegex(RuntimeError, "assignment failure"):
                    await run.execute(
                        [sys.executable, str(FIXTURE)],
                        json.dumps(
                            {"mode": "hang_tree", "pid_file": str(Path(directory) / "unused.json")}
                        ).encode(),
                        cwd=directory,
                        env=os.environ.copy(),
                        timeout=5,
                    )
            await self.assert_dead([run.process.pid])
            self.assertFalse((Path(directory) / "unused.json").exists())
            self.assertTrue(run.state["process_exited"])

    async def assert_dead(self, pids):
        for _ in range(100):
            if not any(process_alive(pid) for pid in pids):
                return
            await asyncio.sleep(0.02)
        self.fail(f"Owned child processes survived cleanup: {pids}")

    async def exercise(self, mode, cancel=False):
        with tempfile.TemporaryDirectory() as directory:
            pid_file = Path(directory) / "pids.json"
            run = ProcessRun()
            task = asyncio.create_task(
                run.execute(
                    [sys.executable, str(FIXTURE)],
                    json.dumps({"mode": mode, "pid_file": str(pid_file)}).encode(),
                    cwd=directory,
                    env=os.environ.copy(),
                    timeout=2,
                )
            )
            if cancel:
                for _ in range(100):
                    if pid_file.exists():
                        break
                    await asyncio.sleep(0.02)
                self.assertTrue(pid_file.exists(), "fixture never created descendants")
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
            elif mode == "hang_tree":
                with self.assertRaises(asyncio.TimeoutError):
                    await task
            else:
                await task
            if mode == "crash":
                self.assertEqual(run.process.returncode, 7)
                self.assertIn(b"{broken", run.stdout)
            else:
                pids = json.loads(pid_file.read_text(encoding="utf-8"))
                await self.assert_dead(list(pids.values()))
                self.assertIn(b'"ready": true', run.stdout)
            self.assertTrue(run.state["process_exited"])
            self.assertTrue(run.state["scope_assigned"])
            self.assertTrue(run.state["scope_closed"])
            self.assertIsNone(run.state["cleanup_error"])

    async def test_timeout_kills_parent_and_descendant(self):
        await self.exercise("hang_tree")

    async def test_cancellation_kills_parent_and_descendant(self):
        await self.exercise("hang_tree", cancel=True)

    async def test_normal_exit_also_removes_background_descendant(self):
        await self.exercise("exit_tree")

    async def test_abnormal_exit_preserves_output_and_code(self):
        await self.exercise("crash")


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
def test_four_mib_hard_limit_still_terminates_owned_diagnostic_process(tmp_path, stream):
    limit = 4 * 1024 * 1024

    async def exercise():
        selected = ProcessRun()
        code = (
            "import os,time; os.write("
            + ("1" if stream == "stdout" else "2")
            + ',b"x"*'
            + str(limit + 65536)
            + "); time.sleep(30)"
        )
        with pytest.raises(RuntimeError, match="AgentOutputLimitExceeded"):
            await selected.execute(
                [sys.executable, "-B", "-c", code],
                b"",
                cwd=tmp_path,
                env=dict(os.environ),
                timeout=20,
                output_limit=limit,
                fail_on_output_limit=True,
            )
        assert getattr(selected, stream + "_truncated")
        assert len(getattr(selected, stream)) == limit
        assert selected.state["scope_closed"] and selected.state["process_exited"]
        assert selected.state["cleanup_error"] is None and not process_alive(selected.process.pid)

    asyncio.run(exercise())
