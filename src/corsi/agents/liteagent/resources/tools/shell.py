# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Run a command through the framework's managed process supervisor."""

import json
import math
import os
from shutil import which

from corsi.substrate.process.supervision import ProcessRun

TOOLS = [
    {
        "name": "shell",
        "description": "Run a task command and report its exit status and bounded combined output.",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Script for the platform shell."},
                "cwd": {
                    "type": "string",
                    "description": "Working directory, relative to the task directory by default.",
                },
                "timeout": {
                    "type": "number",
                    "exclusiveMinimum": 0,
                    "description": "Time limit in seconds. Defaults to 60.",
                },
            },
            "required": ["command"],
            "additionalProperties": False,
        },
    },
]


def _arguments(command):
    if os.name != "nt":
        return ["/bin/sh", "-c", command]
    executable = which("powershell.exe") or which("pwsh")
    if not executable:
        raise RuntimeError("PowerShell executable is unavailable")
    utf8 = "[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false); "
    return [executable, "-NoProfile", "-NonInteractive", "-Command", utf8 + command]


async def shell(args, invocation):
    command = args.get("command")
    if not isinstance(command, str) or not command.strip():
        raise ValueError("Supply a shell command")
    seconds = args.get("timeout", 60)
    if isinstance(seconds, bool) or not isinstance(seconds, (float, int)):
        raise ValueError("Shell timeout must be a number")
    if not 0 < seconds < math.inf:
        raise ValueError("Shell timeout must be positive and finite")
    cwd = args.get("cwd", ".")
    if not isinstance(cwd, str) or not cwd:
        raise ValueError("Supply a valid shell working directory")
    work = (invocation.context.working_dir / cwd).resolve(strict=True)
    process = ProcessRun()
    expired = False
    try:
        await process.execute(
            _arguments(command),
            b"",
            cwd=work,
            env=os.environ.copy(),
            timeout=seconds,
            merge_stderr=True,
            output_limit=32768,
        )
    except TimeoutError:
        expired = True
    if process.cleanup_error:
        raise RuntimeError(f"Shell cleanup failed: {process.cleanup_error}")
    return json.dumps(
        {
            "exit_code": process.process.returncode,
            "timed_out": expired,
            "truncated": process.stdout_truncated,
            "output": process.stdout.decode("utf-8", errors="replace"),
        },
        ensure_ascii=False,
    )
