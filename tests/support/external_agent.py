# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Importable hanging client for supervised external-call interruption tests."""

import asyncio
import os
import sys
from pathlib import Path

from corsi.substrate.process.supervision import ProcessRun


class HangingAgent:
    usage_protocol = "corsi.external-agent.v1"

    async def invoke(self, **kwargs):
        await asyncio.sleep(60)


class ProcessAgent(HangingAgent):
    def __init__(self, pid_file):
        self.pid_file = pid_file

    async def invoke(self, **kwargs):
        code = "import os,time,pathlib; pathlib.Path(__import__('sys').argv[1]).write_text(str(os.getpid())); time.sleep(60)"
        await ProcessRun().execute(
            [sys.executable, "-c", code, self.pid_file],
            b"",
            cwd=Path.cwd(),
            env=dict(os.environ),
            timeout=60,
        )
