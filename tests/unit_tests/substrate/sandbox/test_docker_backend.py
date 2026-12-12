# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Unit tests for DockerSandboxBackend with mock DockerAPI engine."""

from __future__ import annotations

import asyncio
import io
import struct
import tarfile
import time
from pathlib import Path
from typing import Any

import pytest

from corsi.substrate.sandbox.backends.docker_backend import (
    DockerSandboxBackend,
    build_hardened_host_config,
    confirm_container_absent,
    verify_docker_runtime,
)
from corsi.substrate.sandbox.backends.protocol import SandboxSpec, SandboxUnavailableError
from corsi.substrate.sandbox.docker_api import DockerError
from corsi.substrate.telemetry.observation_stream import ObservationStream


def _frame(channel: int, payload: bytes) -> bytes:
    return struct.pack(">B3xI", channel, len(payload)) + payload


class _MockDockerEngine:
    def __init__(
        self,
        *,
        runtimes: dict[str, Any] | None = None,
        version: dict[str, Any] | None = None,
        exec_delay: float = 0.0,
        exec_exit_code: int = 0,
        exec_stdout: bytes = b"ok\n",
        exec_stderr: bytes = b"",
        keep_container_on_delete: bool = False,
        copy_out_archive: bytes | None = None,
    ) -> None:
        self.runtimes = {"runc": {"path": "runc"}} if runtimes is None else runtimes
        self.version = {"Version": "26.1.0", "ApiVersion": "1.45"} if version is None else version
        self.exec_delay = exec_delay
        self.exec_exit_code = exec_exit_code
        self.exec_stdout = exec_stdout
        self.exec_stderr = exec_stderr
        self.keep_container_on_delete = keep_container_on_delete
        self.copy_out_archive = copy_out_archive

        self.calls: list[tuple[str, str, Any]] = []
        self.containers: dict[str, dict[str, Any]] = {}
        self.execs: dict[str, dict[str, Any]] = {}
        self.copied_in: list[tuple[str, bytes]] = []

    def json(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        self.calls.append((method, path, body))
        if method == "GET" and path == "/info":
            return {"Runtimes": self.runtimes}
        if method == "GET" and path == "/version":
            return self.version
        if method == "POST" and path.startswith("/containers/create"):
            cid = f"cid-{len(self.containers) + 1}"
            self.containers[cid] = {"Id": cid, "Config": body, "Running": False}
            return {"Id": cid}
        if method == "POST" and path.endswith("/start") and path.startswith("/containers/"):
            cid = path.split("/")[2]
            self.containers[cid]["Running"] = True
            return {}
        if method == "POST" and path.endswith("/exec") and path.startswith("/containers/"):
            eid = f"eid-{len(self.execs) + 1}"
            self.execs[eid] = {"Id": eid, "Cfg": body}
            return {"Id": eid}
        if method == "GET" and path.startswith("/exec/") and path.endswith("/json"):
            return {"ExitCode": self.exec_exit_code, "Running": False}
        if method == "GET" and path.startswith("/containers/") and path.endswith("/json"):
            cid = path.split("/")[2]
            if cid not in self.containers:
                raise DockerError(404)
            return self.containers[cid]
        raise AssertionError(f"Unexpected json call: {method} {path}")

    def request(
        self,
        method: str,
        path: str,
        body: bytes | dict[str, Any] | None = None,
        *,
        archive: bool = False,
    ) -> bytes:
        self.calls.append((method, path, body))
        if method == "PUT" and "/archive" in path:
            assert archive is True
            assert isinstance(body, bytes)
            self.copied_in.append((path, body))
            return b""
        if method == "POST" and path.startswith("/exec/") and path.endswith("/start"):
            if self.exec_delay > 0:
                time.sleep(self.exec_delay)
            return _frame(1, self.exec_stdout) + _frame(2, self.exec_stderr)
        if method == "GET" and "/archive" in path:
            assert self.copy_out_archive is not None
            return self.copy_out_archive
        if method == "DELETE" and path.startswith("/containers/"):
            cid = path.split("/")[2].split("?")[0]
            if not self.keep_container_on_delete:
                self.containers.pop(cid, None)
            return b""
        raise AssertionError(f"Unexpected request call: {method} {path}")


def _make_spec(level: str = "runc", network: str = "no-network") -> SandboxSpec:
    return SandboxSpec(
        run_id="run-1",
        execution_id="exec-1",
        role="candidate",
        isolation_level=level,  # type: ignore[arg-type]
        network_mode=network,  # type: ignore[arg-type]
        cpu_quota_cores=2,
        memory_limit_bytes=512 * 1024 * 1024,
        pids_limit=256,
        env_whitelist={"OPENAI_BASE_URL": "http://gateway:8080/v1"},
    )


@pytest.mark.unit
def test_preflight_runc_vs_runsc_and_zero_fallback() -> None:
    runc_only = _MockDockerEngine(runtimes={"runc": {"path": "runc"}})
    backend = DockerSandboxBackend(engine=runc_only)
    asyncio.run(backend.preflight("runc"))
    caps = backend.resource_capabilities()
    assert caps.backend_type == "docker_runc"
    assert caps.isolation_level == "runc"
    assert caps.supports_offline_nic_removal is True
    assert caps.supports_cgroup_v2_memory_current is True
    assert caps.supports_snapshot_resume is False

    # Missing runsc MUST raise SandboxUnavailableError with ZERO fallback to runc
    with pytest.raises(SandboxUnavailableError, match="runsc"):
        asyncio.run(backend.preflight("runsc"))

    # Missing version info also blocks runsc
    no_version = _MockDockerEngine(runtimes={"runc": {}, "runsc": {"path": "/usr/bin/runsc"}}, version={})
    with pytest.raises(SandboxUnavailableError, match="runsc"):
        asyncio.run(DockerSandboxBackend(engine=no_version).preflight("runsc"))

    # With runsc + version present, runsc succeeds
    with_runsc = _MockDockerEngine(runtimes={"runc": {"path": "runc"}, "runsc": {"path": "/usr/bin/runsc"}})
    strong_backend = DockerSandboxBackend(engine=with_runsc)
    asyncio.run(strong_backend.preflight("runsc"))
    assert strong_backend.resource_capabilities().backend_type == "docker_runsc"

    # verify_exec_probe failure raises SandboxUnavailableError
    failing_probe = DockerSandboxBackend(engine=with_runsc, verify_exec_probe=lambda _lvl: False)
    with pytest.raises(SandboxUnavailableError):
        asyncio.run(failing_probe.preflight("runc"))


@pytest.mark.unit
def test_create_container_security_config_runc_vs_runsc() -> None:
    engine = _MockDockerEngine(runtimes={"runc": {}, "runsc": {"path": "/usr/bin/runsc"}})
    backend = DockerSandboxBackend(engine=engine)

    h1 = asyncio.run(backend.create(_make_spec("runc", "no-network")))
    c1_cfg = engine.containers["cid-1"]["Config"]
    host1 = c1_cfg["HostConfig"]
    assert host1["CapDrop"] == ["ALL"]
    assert host1["SecurityOpt"] == ["no-new-privileges"]
    assert host1["Mounts"] == []
    assert host1["NetworkMode"] == "none"
    assert host1["NanoCpus"] == 2_000_000_000
    assert host1["Memory"] == 512 * 1024 * 1024
    assert host1["PidsLimit"] == 256
    assert "Runtime" not in host1
    assert "GOMAXPROCS=2" in c1_cfg["Env"]
    assert "MAKEFLAGS=-j2" in c1_cfg["Env"]
    assert "OPENAI_BASE_URL=http://gateway:8080/v1" in c1_cfg["Env"]
    assert c1_cfg["Labels"] == {"corsi.run": "run-1", "corsi.execution": "exec-1", "corsi.role": "candidate"}

    h2 = asyncio.run(backend.create(_make_spec("runsc", "egress-gateway")))
    host2 = engine.containers["cid-2"]["Config"]["HostConfig"]
    assert host2["Runtime"] == "runsc"
    assert host2["NetworkMode"] != "none"
    assert h1 != h2

    # trusted_mounts (SB-P4) and copy_in validation
    mounted_backend = DockerSandboxBackend(
        engine=engine,
        trusted_mounts=[{"Type": "bind", "Source": "/opt/readonly", "Target": "/opt/readonly", "ReadOnly": True}],
    )
    h3 = asyncio.run(mounted_backend.create(_make_spec("runc")))
    assert engine.containers["cid-3"]["Config"]["HostConfig"]["Mounts"] == [
        {"Type": "bind", "Source": "/opt/readonly", "Target": "/opt/readonly", "ReadOnly": True}
    ]
    asyncio.run(mounted_backend.copy_in(h3, b"tar-bytes", "/tmp/workspace"))
    assert engine.copied_in[-1][0] == "/containers/cid-3/archive?path=/tmp/workspace"
    with pytest.raises(ValueError, match="canonical absolute POSIX"):
        asyncio.run(mounted_backend.copy_in(h3, b"tar-bytes", "relative/path"))
    with pytest.raises(ValueError, match="canonical absolute POSIX"):
        asyncio.run(mounted_backend.copy_in(h3, b"tar-bytes", "/tmp/../etc"))


@pytest.mark.unit
def test_exec_timeout_memory_copy_out_and_destroy(tmp_path: Path) -> None:
    # Prepare tar with SUID file and symlink for copy_out sanitization check
    suid_tar_buf = io.BytesIO()
    with tarfile.open(fileobj=suid_tar_buf, mode="w") as archive:
        info = tarfile.TarInfo("result.txt")
        data = b"hello"
        info.size = len(data)
        info.mode = 0o4755
        archive.addfile(info, io.BytesIO(data))

    cgroup_dir = tmp_path / "cgroup"
    (cgroup_dir / "cid-1").mkdir(parents=True)
    (cgroup_dir / "cid-1" / "memory.current").write_text("1048576\n", encoding="utf-8")

    engine = _MockDockerEngine(
        exec_stdout=b"out-line\n",
        exec_stderr=b"err-line\n",
        copy_out_archive=suid_tar_buf.getvalue(),
    )
    event_log = ObservationStream(tmp_path / "events", "run-1")
    backend = DockerSandboxBackend(engine=engine, cgroup_base=cgroup_dir, event_log=event_log)
    hid = asyncio.run(backend.create(_make_spec("runc")))

    res = asyncio.run(backend.exec(hid, ["/bin/echo", "ok"], command_id="cmd-1", timeout_sec=2.0))
    assert res.exit_code == 0
    assert res.timed_out is False
    assert res.stdout == "out-line\n"
    assert res.stderr == "err-line\n"
    assert res.peak_memory_bytes == 1048576

    records, _ = event_log.read_after(limit=100)
    events = [r for r in records if r.get("command_id") == "cmd-1"]
    assert len(events) == 1
    assert events[0]["kind"] == "sandbox_exec"
    assert events[0]["run_id"] == "run-1"
    assert events[0]["execution_id"] == "exec-1"
    assert events[0]["payload"]["backend_type"] == "docker_runc"
    assert events[0]["payload"]["exit_code"] == 0
    assert events[0]["payload"]["timed_out"] is False

    clean_bytes, meta = asyncio.run(backend.copy_out(hid, ["result.txt"]))
    assert meta["files"][0]["mode"] == 0o755
    with tarfile.open(fileobj=io.BytesIO(clean_bytes), mode="r:*") as clean_tar:
        assert clean_tar.getmember("result.txt").mode == 0o755

    assert asyncio.run(backend.destroy(hid)) is True
    # Confirm GET /containers/{cid}/json was called after DELETE
    assert any(m == "GET" and p == "/containers/cid-1/json" for m, p, _ in engine.calls)

    # Timeout test -> exit_code 124 and logs sandbox_exec with timed_out=True
    slow_engine = _MockDockerEngine(exec_delay=0.5)
    slow_backend = DockerSandboxBackend(
        engine=slow_engine,
        memory_reader=lambda _cid: 2048,
        event_log=event_log,
    )
    slow_hid = asyncio.run(slow_backend.create(_make_spec("runsc")))
    timed = asyncio.run(slow_backend.exec(slow_hid, ["/bin/sleep", "5"], command_id="cmd-to", timeout_sec=0.05))
    assert timed.timed_out is True
    assert timed.exit_code == 124
    assert timed.peak_memory_bytes == 2048

    records, _ = event_log.read_after(limit=100)
    to_events = [r for r in records if r.get("command_id") == "cmd-to"]
    assert len(to_events) == 1
    assert to_events[0]["kind"] == "sandbox_exec"
    assert to_events[0]["payload"]["backend_type"] == "docker_runsc"
    assert to_events[0]["payload"]["exit_code"] == 124
    assert to_events[0]["payload"]["timed_out"] is True

    # Destroy returns False if container still present on inspect
    sticky_engine = _MockDockerEngine(keep_container_on_delete=True)
    sticky_backend = DockerSandboxBackend(engine=sticky_engine)
    sticky_hid = asyncio.run(sticky_backend.create(_make_spec("runc")))
    assert asyncio.run(sticky_backend.destroy(sticky_hid)) is False


@pytest.mark.unit
def test_shared_docker_helpers() -> None:
    runc_engine = _MockDockerEngine(runtimes={"runc": {"path": "runc"}})
    assert verify_docker_runtime(runc_engine, "runc") == {}
    with pytest.raises(SandboxUnavailableError, match="runsc"):
        verify_docker_runtime(runc_engine, "runsc")

    runsc_engine = _MockDockerEngine(runtimes={"runc": {}, "runsc": {"path": "/usr/bin/runsc"}})
    info = verify_docker_runtime(runsc_engine, "runsc")
    assert "runsc" in info["Runtimes"]

    cfg = build_hardened_host_config(
        network_mode="none",
        runtime="runsc",
        memory_bytes=128 * 1024 * 1024,
        pids_limit=64,
        nano_cpus=None,
        mounts=None,
        log_config={"Type": "json-file"},
    )
    assert cfg["CapDrop"] == ["ALL"]
    assert cfg["SecurityOpt"] == ["no-new-privileges"]
    assert cfg["Runtime"] == "runsc"
    assert "NanoCpus" not in cfg
    assert "Mounts" not in cfg
    assert cfg["LogConfig"] == {"Type": "json-file"}

    assert confirm_container_absent(runc_engine, "missing-cid") is True
    runc_engine.containers["present-cid"] = {"Id": "present-cid"}
    assert confirm_container_absent(runc_engine, "present-cid") is False
