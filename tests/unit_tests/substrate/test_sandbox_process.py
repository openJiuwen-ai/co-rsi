# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import base64
import subprocess
import sys
import time

import pytest

from corsi.kernel.execution.supervisor import ExecutionUncertain
from corsi.substrate import sandbox as sandbox_pkg
from corsi.substrate.sandbox import SandboxError, execute
from corsi.substrate.sandbox.backends.protocol import (
    BackendCapabilities,
    ExecResult,
    SandboxUnavailableError,
)
from corsi.substrate.storage.policy_guard import PolicyGuard, PolicySpec


def request(code):
    return dict(
        run_id="run",
        execution_id="one",
        task_id="task",
        profile="process",
        deadline=time.time() + 10,
        argv=[sys.executable, "-c", code],
        files={},
        result_paths=[],
    )


def test_process_result_reused_and_payload_conflict_rejected(tmp_path):
    dispatches = tmp_path / "dispatches.txt"
    payload = request(
        "from pathlib import Path\n"
        f"with Path({str(dispatches)!r}).open('a', encoding='utf-8') as stream:\n"
        "    stream.write('run\\n')\n"
        "print('done')"
    )
    result = execute(payload, directory=tmp_path)
    assert result["status"] == "completed" and result["cleanup_confirmed"]
    assert base64.b64decode(result["result"]["stdout"]) == b"done\n"
    assert execute(payload, directory=tmp_path)["result"] == result["result"]
    with pytest.raises(ExecutionUncertain):
        execute(dict(payload, argv=[sys.executable, "-c", "print('other')"]), directory=tmp_path)
    assert dispatches.read_text(encoding="utf-8").splitlines() == ["run"]


def test_expired_process_never_starts(tmp_path):
    payload = dict(request("raise AssertionError('must not start')"), deadline=time.time() - 1)
    with pytest.raises(TimeoutError):
        execute(payload, directory=tmp_path)
    assert not list(tmp_path.glob("*-workspace"))


def test_restricted_cannot_silently_fallback(monkeypatch, tmp_path):
    from corsi.substrate.sandbox import process as process_mod

    def forbid_process(*_args, **_kwargs):
        raise AssertionError("restricted must never fall back to process.execute")

    monkeypatch.setattr(process_mod, "execute", forbid_process)

    # Pure native Windows is rejected without silent fallback.
    with pytest.raises(SandboxError, match="Windows"):
        execute(dict(request("print(1)"), profile="restricted", platform="win32"), directory=tmp_path)

    # Failed preflight is rejected without silent fallback.
    class UnavailableBackend:
        async def preflight(self, required_level):
            raise SandboxUnavailableError(f"{required_level} unavailable")

    monkeypatch.setattr(sandbox_pkg, "resolve_backend", lambda *_a, **_kw: UnavailableBackend())
    with pytest.raises(SandboxError, match="unavailable"):
        execute(dict(request("print(1)"), profile="restricted"), directory=tmp_path)


def test_restricted_seatbelt_end_to_end_on_darwin(tmp_path):
    if sys.platform != "darwin":
        pytest.skip("Seatbelt runtime test requires macOS")

    probe = subprocess.run(
        ["/usr/bin/sandbox-exec", "-p", "(version 1)(allow default)", "/bin/echo", "ok"],
        capture_output=True,
        text=True,
        check=False,
    )
    if probe.returncode != 0 and "sandbox_apply" in probe.stderr:
        with pytest.raises(SandboxUnavailableError):
            execute(dict(request("print(1)"), profile="restricted"), directory=tmp_path)
        pytest.skip("Outer OS Seatbelt blocks nested sandbox-exec (Operation not permitted)")

    outside = tmp_path / "outside.txt"
    payload = dict(
        request(
            "from pathlib import Path\n"
            f"out = Path({str(outside)!r})\n"
            "try:\n"
            "    out.write_text('escape', encoding='utf-8')\n"
            "except OSError as exc:\n"
            "    print('BLOCKED:' + type(exc).__name__)\n"
            "Path('inside.txt').write_text('ok', encoding='utf-8')\n"
        ),
        profile="restricted",
        files={"seed.txt": base64.b64encode(b"seed").decode("ascii")},
        result_paths=["inside.txt"],
    )
    res = execute(payload)
    assert res["status"] == "completed"
    assert res["cleanup_confirmed"] is True
    assert res["backend_type"] == "seatbelt_darwin"
    assert not outside.exists()
    assert b"BLOCKED:" in base64.b64decode(res["result"]["stdout"])
    assert base64.b64decode(res["result"]["files"]["inside.txt"]) == b"ok"


def test_execute_enforces_policy_guard_and_sanitizes_restricted_env(monkeypatch, tmp_path):
    guard = PolicyGuard(
        PolicySpec(
            writable_globs=("out/**",),
            denied_globs=("secrets/**",),
            deny_tools=(),
        )
    )

    # Blocked write path in argv raises PermissionError on process profile.
    denied_cmd = dict(request("print('should not run')"), argv=["sh", "-c", "echo x > secrets/key.txt"])
    with pytest.raises(PermissionError, match="Blocked by PolicyGuard"):
        execute(denied_cmd, directory=tmp_path, policy_guard=guard)

    # Blocked result_paths also raises PermissionError on restricted profile.
    denied_restricted = dict(
        request("print('should not run')"),
        profile="restricted",
        result_paths=["secrets/leak.txt"],
    )
    with pytest.raises(PermissionError, match="Blocked by PolicyGuard"):
        execute(denied_restricted, policy_guard=guard)

    # env_whitelist in restricted profile strips OPENAI_API_KEY & LD_PRELOAD while keeping safe vars.
    captured_specs = []

    class _RecordingBackend:
        async def preflight(self, required_level):
            assert required_level == "os_light"

        def resource_capabilities(self):
            return BackendCapabilities("bwrap_linux", "os_light", False, True, False)

        async def create(self, spec):
            captured_specs.append(spec)
            return "h-1"

        async def copy_in(self, handle_id, tar_stream, dest_dir):
            return None

        async def exec(self, handle_id, argv, *, command_id, timeout_sec, no_change_timeout_sec=None):
            return ExecResult(command_id=command_id, exit_code=0, stdout="ok", stderr="", duration_ms=1,
                              peak_memory_bytes=None, timed_out=False)

        async def copy_out(self, handle_id, paths):
            return b"", {"files": [], "rejected": []}

        async def destroy(self, handle_id):
            return True

    monkeypatch.setattr(sandbox_pkg, "resolve_backend", lambda *_a, **_kw: _RecordingBackend())
    restricted_req = dict(
        request("print(1)"),
        profile="restricted",
        result_paths=["out/ok.txt"],
        env_whitelist={
            "OPENAI_API_KEY": "sk-leak",
            "LD_PRELOAD": "/tmp/evil.so",
            "LANG": "C.UTF-8",
            "CUSTOM_SAFE": "yes",
        },
    )
    res = execute(restricted_req, policy_guard=guard)
    assert res["status"] == "completed"
    assert len(captured_specs) == 1
    env_passed = dict(captured_specs[0].env_whitelist)
    assert "OPENAI_API_KEY" not in env_passed
    assert "LD_PRELOAD" not in env_passed
    assert env_passed["LANG"] == "C.UTF-8"
    assert env_passed["CUSTOM_SAFE"] == "yes"
