# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Bounded external commands for adapters and environment probes."""

import asyncio
import os
import signal
import subprocess
import sys
from pathlib import Path, PureWindowsPath


def run(command, *, cwd=None, timeout, env=None):
    """Run one command to completion and kill its process tree on the deadline.

    ``stdout`` and ``stderr`` are returned as text decoded with the local
    filesystem encoding. A timeout is reported explicitly instead of raising, so
    callers can distinguish an exhausted candidate from a facility error.
    """
    result = run_binary(command, cwd=cwd, timeout=timeout, env=env)
    return dict(result, stdout=_text(result["stdout"]), stderr=_text(result["stderr"]))


def run_binary(command, *, cwd=None, timeout, env=None, data=None):
    """Preserve archive bytes on both POSIX and Windows."""
    options = dict(
        cwd=str(cwd) if cwd is not None else None,
        env=env,
        stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if os.name == "nt":
        options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        options["start_new_session"] = True
    process = subprocess.Popen([str(part) for part in command], **options)
    try:
        out, err = process.communicate(input=data, timeout=timeout)
        return dict(code=process.returncode, stdout=out, stderr=err, timed_out=False)
    except subprocess.TimeoutExpired:
        terminate(process)
        out, err = process.communicate()
        return dict(code=process.returncode, stdout=out, stderr=err, timed_out=True)


def terminate(process):
    """Kill the process and its descendants before the adapter returns."""
    if process.poll() is not None:
        return
    try:
        if os.name == "nt":
            system_root = PureWindowsPath(os.environ.get("SystemRoot", r"C:\Windows"))
            if not system_root.is_absolute():
                system_root = PureWindowsPath(r"C:\Windows")
            taskkill = system_root / "System32" / "taskkill.exe"
            subprocess.run(
                [str(taskkill), "/T", "/F", "/PID", str(process.pid)],
                capture_output=True,
                check=False,
            )
        else:
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
    except OSError:
        pass
    try:
        process.kill()
    except OSError:
        pass


def bash_command(script):
    """Wrap a shell snippet for the local platform (POSIX or Windows)."""
    if os.name == "nt":
        return ["powershell", "-NoProfile", "-Command", script]
    return ["bash", "-lc", script]


def _text(data):
    return (data or b"").decode(sys.getfilesystemencoding() or "utf-8", "replace")


def run_supervised(arguments, *, cancelled=lambda: False, timeout=600):
    """Run a cancellable command with bounded output and confirmed process cleanup."""
    from corsi.substrate.process.supervision import ProcessRun

    async def invoke():
        process_run = ProcessRun()
        task = asyncio.create_task(
            process_run.execute(
                [str(value) for value in arguments],
                b"",
                cwd=Path.cwd(),
                env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"),
                timeout=timeout,
                output_limit=4 * 1024 * 1024,
                fail_on_output_limit=True,
            )
        )
        while not task.done():
            if cancelled():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
                raise InterruptedError("Backend preparation cancelled")
            await asyncio.wait([task], timeout=0.1)
        output, errors = await task
        if process_run.cleanup_error or process_run.process.returncode:
            from corsi.substrate.telemetry.log_redaction import redact_text, secrets_from

            detail = redact_text((output + errors).decode("utf-8", errors="replace"), secrets_from())[-2500:]
            raise RuntimeError(f"Backend tool failed: {Path(str(arguments[0])).name}; " + detail)
        return output.decode("utf-8").strip()

    return asyncio.run(invoke())
