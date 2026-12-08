# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Bounded child-process lifetime for adapter runs (Windows Job / POSIX session)."""

import asyncio
import ctypes
import os
import signal
import sys
from contextlib import asynccontextmanager, contextmanager
from contextvars import ContextVar
from ctypes import wintypes
from pathlib import Path

_BYPASS_CHILD_LOOPBACK_PROXY = ContextVar("bypass_child_loopback_proxy", default=False)
_LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")


@contextmanager
def bypass_child_loopback_proxy():
    """Let supervised children reach a trusted loopback service directly."""
    token = _BYPASS_CHILD_LOOPBACK_PROXY.set(True)
    try:
        yield
    finally:
        _BYPASS_CHILD_LOOPBACK_PROXY.reset(token)


def _child_environment(env):
    if not _BYPASS_CHILD_LOOPBACK_PROXY.get():
        return env
    result = dict(env)
    for key, fallback in (("NO_PROXY", "no_proxy"), ("no_proxy", "NO_PROXY")):
        configured = env.get(key, env.get(fallback, ""))
        if configured.strip() == "*":
            result[key] = configured
            continue
        existing = (item.strip() for item in configured.split(","))
        result[key] = ",".join(dict.fromkeys((*filter(None, existing), *_LOOPBACK_HOSTS)))
    return result


class ExecutionUncertain(RuntimeError):
    """A previous call cannot yet be proven terminated and safe to resume."""


def _windows_api():
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    api.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    api.CreateJobObjectW.restype = wintypes.HANDLE
    api.SetInformationJobObject.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.DWORD,
    ]
    api.SetInformationJobObject.restype = wintypes.BOOL
    api.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    api.AssignProcessToJobObject.restype = wintypes.BOOL
    api.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    api.OpenProcess.restype = wintypes.HANDLE
    api.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    api.GetExitCodeProcess.restype = wintypes.BOOL
    api.CloseHandle.argtypes = [wintypes.HANDLE]
    api.CloseHandle.restype = wintypes.BOOL
    return api


class _ThreadEntry(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD),
        ("usage", wintypes.DWORD),
        ("thread_id", wintypes.DWORD),
        ("owner_pid", wintypes.DWORD),
        ("base_priority", wintypes.LONG),
        ("delta_priority", wintypes.LONG),
        ("flags", wintypes.DWORD),
    ]


def _resume_suspended_process(pid):
    """Resume documented Win32 thread handles only after job assignment.

    asyncio/Popen closes CreateProcess's primary thread handle. The thread
    snapshot recovers that handle while the primary thread is still suspended.
    """
    api = _windows_api()
    api.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    api.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    api.Thread32First.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ThreadEntry)]
    api.Thread32First.restype = wintypes.BOOL
    api.Thread32Next.argtypes = api.Thread32First.argtypes
    api.Thread32Next.restype = wintypes.BOOL
    api.OpenThread.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    api.OpenThread.restype = wintypes.HANDLE
    api.ResumeThread.argtypes = [wintypes.HANDLE]
    api.ResumeThread.restype = wintypes.DWORD
    snapshot = api.CreateToolhelp32Snapshot(0x00000004, 0)  # SNAPTHREAD
    if snapshot == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    resumed = False
    try:
        row = _ThreadEntry()
        row.size = ctypes.sizeof(row)
        present = api.Thread32First(snapshot, ctypes.byref(row))
        while present:
            if row.owner_pid == pid:
                thread = api.OpenThread(0x0002, False, row.thread_id)  # SUSPEND_RESUME
                if not thread:
                    raise ctypes.WinError(ctypes.get_last_error())
                try:
                    count = api.ResumeThread(thread)
                    if count == 0xFFFFFFFF:
                        raise ctypes.WinError(ctypes.get_last_error())
                    resumed |= count > 0
                finally:
                    api.CloseHandle(thread)
            row.size = ctypes.sizeof(row)
            present = api.Thread32Next(snapshot, ctypes.byref(row))
    finally:
        api.CloseHandle(snapshot)
    if not resumed:
        raise RuntimeError("No suspended primary thread was resumed")


class _BasicLimits(ctypes.Structure):
    _fields_ = [
        ("process_time", ctypes.c_int64),
        ("job_time", ctypes.c_int64),
        ("flags", wintypes.DWORD),
        ("min_ws", ctypes.c_size_t),
        ("max_ws", ctypes.c_size_t),
        ("active", wintypes.DWORD),
        ("affinity", ctypes.c_size_t),
        ("priority", wintypes.DWORD),
        ("scheduling", wintypes.DWORD),
    ]


class _IoCounters(ctypes.Structure):
    _fields_ = [
        ("read_ops", ctypes.c_uint64),
        ("write_ops", ctypes.c_uint64),
        ("other_ops", ctypes.c_uint64),
        ("read_bytes", ctypes.c_uint64),
        ("write_bytes", ctypes.c_uint64),
        ("other_bytes", ctypes.c_uint64),
    ]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [
        ("basic", _BasicLimits),
        ("io", _IoCounters),
        ("process_memory", ctypes.c_size_t),
        ("job_memory", ctypes.c_size_t),
        ("peak_process_memory", ctypes.c_size_t),
        ("peak_job_memory", ctypes.c_size_t),
    ]


class _Scope:
    def __init__(self):
        self.pid = None
        self.assigned = False
        self.closed = False
        self.strategy = "windows_job" if os.name == "nt" else "posix_session"
        self.handle = None
        if os.name == "nt":
            self.api = _windows_api()
            self.handle = self.api.CreateJobObjectW(None, None)
            if not self.handle:
                raise ctypes.WinError(ctypes.get_last_error())
            limits = _ExtendedLimits()
            limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if not self.api.SetInformationJobObject(self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
                error = ctypes.get_last_error()
                self.api.CloseHandle(self.handle)
                self.handle = None
                raise ctypes.WinError(error)

    def attach(self, pid):
        self.pid = pid
        if os.name == "nt":
            handle = self.api.OpenProcess(0x0100 | 0x0001, False, pid)  # SET_QUOTA | TERMINATE
            if not handle:
                raise ctypes.WinError(ctypes.get_last_error())
            try:
                if not self.api.AssignProcessToJobObject(self.handle, handle):
                    raise ctypes.WinError(ctypes.get_last_error())
            finally:
                self.api.CloseHandle(handle)
        self.assigned = True

    def terminate_and_confirm(self):
        """Stop a Windows job and observe zero active members before releasing it."""
        from time import monotonic, sleep

        class Accounting(ctypes.Structure):
            _fields_ = [
                ("times", ctypes.c_int64 * 4),
                ("faults", wintypes.DWORD),
                ("total", wintypes.DWORD),
                ("active", wintypes.DWORD),
                ("terminated", wintypes.DWORD),
            ]

        self.api.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        self.api.TerminateJobObject.restype = wintypes.BOOL
        self.api.QueryInformationJobObject.argtypes = [
            wintypes.HANDLE,
            ctypes.c_int,
            ctypes.c_void_p,
            wintypes.DWORD,
            ctypes.c_void_p,
        ]
        self.api.QueryInformationJobObject.restype = wintypes.BOOL
        if not self.api.TerminateJobObject(self.handle, 1):
            raise ctypes.WinError(ctypes.get_last_error())
        deadline = monotonic() + 5
        empty = observations = 0
        while monotonic() < deadline:
            info = Accounting()
            if not self.api.QueryInformationJobObject(self.handle, 1, ctypes.byref(info), ctypes.sizeof(info), None):
                raise ctypes.WinError(ctypes.get_last_error())
            observations += 1
            empty = empty + 1 if info.active == 0 else 0
            if empty == 2:
                return observations, empty
            sleep(0.02)
        raise RuntimeError("Windows Job still has active processes")

    def close(self):
        if self.closed:
            return
        if os.name == "nt" and self.handle:
            if not self.api.CloseHandle(self.handle):
                raise ctypes.WinError(ctypes.get_last_error())
            self.handle = None
        elif os.name != "nt" and self.pid is not None and self.assigned:
            try:
                os.killpg(self.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        self.closed = True


def process_alive(pid):
    """Inspect an owned test/run PID; do not treat permission errors as death."""
    if os.name == "nt":
        api = _windows_api()
        handle = api.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
        if not handle:
            if ctypes.get_last_error() in {87, 1168}:
                return False
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            code = wintypes.DWORD()
            if not api.GetExitCodeProcess(handle, ctypes.byref(code)):
                raise ctypes.WinError(ctypes.get_last_error())
            return code.value == 259  # STILL_ACTIVE
        finally:
            api.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        stat = Path(f"/proc/{pid}/stat")
        if stat.exists() and stat.read_text().rpartition(") ")[2].startswith("Z"):
            return False
        return True
    except ProcessLookupError:
        return False


async def _wait_owned(task):
    """Join an owned task despite repeated caller cancellation.

    Return the cancellation for the owner to propagate after securing the
    spawned process or completing cleanup. Never cancel the owned task.
    """
    cancellation = None
    while True:
        try:
            return await asyncio.shield(task), cancellation
        except asyncio.CancelledError as error:
            if task.cancelled():
                raise
            cancellation = error


class ProcessRun:
    """Attach the scope before writing the request; always kill descendants on exit.

    communicate is shielded so a deadline/cancel does not discard buffered output.
    Windows starts suspended and joins the job before the venv launcher can
    create descendants. This controls lifetime, not filesystem/network access.
    """

    def __init__(self):
        self.process = None
        self.communication = None
        self.scope = None
        self._scope_identity = None
        self.stdout = b""
        self.stderr = b""
        self.reason = "not_started"
        self.cleanup_error = None
        self.stdout_truncated = False
        self.stderr_truncated = False
        self._parent_pipe = None
        self.fail_on_output_limit = False

    @property
    def state(self):
        return {
            "pid": self.process.pid if self.process else None,
            "returncode": self.process.returncode if self.process else None,
            "termination_reason": self.reason,
            "strategy": self.scope.strategy if self.scope else None,
            "scope_assigned": self.scope.assigned if self.scope else False,
            "scope_closed": self.scope.closed if self.scope else False,
            "process_exited": self.process is not None and self.process.returncode is not None,
            "cleanup_error": self.cleanup_error,
        }

    async def execute(
        self,
        command,
        payload,
        *,
        cwd,
        env,
        timeout,
        output_limit=None,
        merge_stderr=False,
        fail_on_output_limit=False,
        on_stdout=None,
    ):
        if output_limit is not None and (type(output_limit) is not int or output_limit <= 0):
            raise ValueError("Output limit must be a positive integer")
        if on_stdout is not None and (output_limit is None or merge_stderr):
            raise ValueError("Streaming stdout requires a separate bounded pipe")
        env = _child_environment(env)
        self.fail_on_output_limit = fail_on_output_limit
        try:
            self.scope = _Scope()
            launch = {"creationflags": 0x00000004} if os.name == "nt" else {"start_new_session": True}
            if os.name != "nt":
                reader, writer = os.pipe()
                self._parent_pipe = (reader, writer)
                launch["pass_fds"] = (reader,)
                command = [
                    sys.executable,
                    str(Path(__file__).with_name("_parent_guard.py")),
                    str(reader),
                    *command,
                ]
            root = env.get("CORSI_EXECUTION_SCOPES") if os.name != "nt" else None
            if os.name != "nt":
                from corsi.kernel.execution.process_scope import (
                    ProcessProbe,
                    async_admission,
                    register,
                )
            else:

                @asynccontextmanager
                async def async_admission(root):
                    yield

            # Admission covers launch and identity publication. The guard waits
            # on the pipe until registration is durable, then checks admission.
            async with async_admission(root):
                pending = None
                if root:
                    import uuid

                    from corsi.kernel.execution.process_scope import write_record

                    pending = Path(root) / ("pending-" + uuid.uuid4().hex)
                    write_record(pending, dict(source="native-agent", owner=os.getpid()))
                spawn = asyncio.create_task(
                    asyncio.create_subprocess_exec(
                        *command,
                        cwd=cwd,
                        env=env,
                        **launch,
                        stdin=asyncio.subprocess.PIPE,
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.STDOUT if merge_stderr else asyncio.subprocess.PIPE,
                    )
                )
                self.process, cancellation = await _wait_owned(spawn)
                self.scope.attach(self.process.pid)
                if os.name != "nt":
                    self._scope_identity = ProcessProbe().identity(self.process.pid)
                if root:
                    register(root, self.process.pid, source="native-agent")
                    pending.unlink()
                if self._parent_pipe is not None:
                    os.close(self._parent_pipe[0])
                    self._parent_pipe = (None, self._parent_pipe[1])
                    os.write(self._parent_pipe[1], b"1")
            if cancellation is not None:
                raise cancellation
            if os.name == "nt":
                _resume_suspended_process(self.process.pid)
            self.communication = asyncio.create_task(
                self.process.communicate(payload)
                if output_limit is None
                else self._communicate_bounded(payload, output_limit, on_stdout)
            )
            self.stdout, self.stderr = await asyncio.wait_for(asyncio.shield(self.communication), timeout)
            if fail_on_output_limit and (self.stdout_truncated or self.stderr_truncated):
                raise RuntimeError("AgentOutputLimitExceeded: process output exceeded its byte limit")
            self.reason = "exited"
            return self.stdout, self.stderr
        except TimeoutError:
            self.reason = "timeout"
            raise
        except asyncio.CancelledError:
            self.reason = "cancelled"
            raise
        except Exception:
            self.reason = "error"
            raise
        finally:
            cleanup = asyncio.create_task(self._cleanup())
            _, cancellation = await _wait_owned(cleanup)
            if self._parent_pipe is not None:
                for descriptor in self._parent_pipe:
                    if descriptor is not None:
                        os.close(descriptor)
                self._parent_pipe = None
            if self.cleanup_error:
                raise ExecutionUncertain("Agent cleanup unconfirmed: " + self.cleanup_error)
            # Retain closed identities, but never signal a reused historical group.
            if self.process is not None and env.get("CORSI_EXECUTION_SCOPES") and os.name != "nt":
                import json

                from corsi.kernel.execution.process_scope import write_record

                record = Path(env["CORSI_EXECUTION_SCOPES"]) / str(self.process.pid)
                if record.exists():
                    row = json.loads(record.read_bytes())
                    write_record(record, dict(row, confirmed_empty=True), replace=True)
            if cancellation is not None:
                self.reason = "cancelled"
                raise cancellation

    async def _communicate_bounded(self, payload, limit, on_stdout):
        """Drain without unbounded memory; reap background children on exit."""

        async def drain(stream, field):
            output = bytearray()
            if stream is None:
                return b""
            while True:
                chunk = await stream.read(64 * 1024)
                if not chunk:
                    break
                remaining = limit - len(output)
                output.extend(chunk[:remaining])
                if on_stdout is not None and field == "stdout_truncated" and remaining:
                    on_stdout(chunk[:remaining])
                if len(chunk) > remaining:
                    setattr(self, field, True)
                    if self.fail_on_output_limit:
                        self.scope.close()
            return bytes(output)

        readers = [
            asyncio.create_task(drain(self.process.stdout, "stdout_truncated")),
            asyncio.create_task(drain(self.process.stderr, "stderr_truncated")),
        ]
        try:
            try:
                self.process.stdin.write(payload)
                await self.process.stdin.drain()
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                self.process.stdin.close()
            # Process.wait() may wait for inherited pipe EOF. Observe exit first,
            # then close the scope so background descendants release those pipes.
            while self.process.returncode is None:
                await asyncio.sleep(0.02)
            self.scope.close()
            result = await asyncio.gather(*readers)
            await self.process.wait()
            return tuple(result)
        finally:
            for reader in readers:
                if not reader.done():
                    reader.cancel()
            await asyncio.gather(*readers, return_exceptions=True)

    async def _cleanup(self):
        import time

        deadline = time.monotonic() + 5
        try:
            if self.scope:
                self.scope.close()
        except Exception as error:
            self.cleanup_error = type(error).__name__
        if self.process is None:
            return
        if self.process.returncode is None:
            try:
                self.process.kill()
            except ProcessLookupError:
                pass
        try:
            if self.communication is None:
                self.communication = asyncio.create_task(self.process.communicate())
            self.stdout, self.stderr = await asyncio.wait_for(
                asyncio.shield(self.communication), max(0.001, deadline - time.monotonic())
            )
            await asyncio.wait_for(self.process.wait(), max(0.001, deadline - time.monotonic()))
            if os.name != "nt":
                import time

                from corsi.kernel.execution.process_scope import confirm_empty

                await asyncio.to_thread(
                    confirm_empty,
                    {self.process.pid},
                    deadline=deadline,
                    terminate=True,
                    identities={self.process.pid: self._scope_identity["start"]} if self._scope_identity else None,
                )
        except Exception as error:
            self.cleanup_error = type(error).__name__
            if self.communication and not self.communication.done():
                self.communication.cancel()
                await asyncio.gather(self.communication, return_exceptions=True)
