# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Source preflight releases its process on timeout or cancellation."""

import asyncio
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from corsi.agents.jiuwenswarm import runner as jiuwen
from corsi.substrate.process.supervision import ProcessRun


class SourcePreflightTests(unittest.IsolatedAsyncioTestCase):
    async def exercise(self, cancel):
        observed = []
        started = asyncio.Event()

        class SlowGit(ProcessRun):
            async def execute(self, command, payload, **options):
                observed.append(self)
                started.set()
                return await super().execute(
                    [sys.executable, "-c", "import time; time.sleep(60)"], payload, **options
                )

        with TemporaryDirectory() as temporary, patch.object(jiuwen, "ProcessRun", SlowGit):
            task = asyncio.create_task(
                jiuwen.verify_source(Path(temporary), "pin", [], timeout=5 if cancel else 0.2)
            )
            await asyncio.wait_for(started.wait(), 3)
            # This heartbeat must run while the Git stand-in is still waiting.
            await asyncio.sleep(0.05)
            self.assertFalse(task.done())
            if cancel:
                task.cancel()
            with self.assertRaises(asyncio.CancelledError if cancel else TimeoutError):
                await asyncio.wait_for(task, 10)
            self.assertEqual(len(observed), 1)
            self.assertTrue(observed[0].state["scope_closed"])
            self.assertTrue(observed[0].state["process_exited"])
            self.assertIsNone(observed[0].cleanup_error)

    async def test_source_timeout_does_not_block_event_loop_and_reaps_process(self):
        await self.exercise(False)

    async def test_source_cancellation_reaps_process(self):
        await self.exercise(True)
