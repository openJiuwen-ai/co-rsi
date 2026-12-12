# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Unit tests for V1 Broker extensions (runsc tier, CPU quota env alignment, ExecutionRecord view)."""

from __future__ import annotations

import base64
import time

import pytest

from corsi.substrate.sandbox.backends.protocol import SandboxUnavailableError
from corsi.substrate.sandbox.broker import Broker
from corsi.substrate.sandbox.client import SandboxError
from tests.support.sandbox_broker import Engine


def _request(**overrides):
    base = {
        "run_id": "run-v1",
        "execution_id": "exec-v1",
        "task_id": "task-v1",
        "profile": "container",
        "deadline": time.time() + 30,
        "image": "sandbox:test",
        "argv": ["/bin/echo", "ok"],
        "files": {"hello.txt": base64.b64encode(b"hello").decode("ascii")},
        "result_paths": ["hello.txt"],
        "gateway_ref": "default",
    }
    base.update(overrides)
    return base


def _make_broker(tmp_path, *, runtimes=None):
    engine = Engine()
    if runtimes is not None:
        orig_json = engine.json

        def json_with_info(method, path, body=None):
            if method == "GET" and path == "/info":
                return {"Runtimes": runtimes}
            return orig_json(method, path, body)

        engine.json = json_with_info
    broker = Broker(
        tmp_path,
        "0123456789abcdef0123456789abcdef",
        gateways={"default": {"max_calls": 4, "llm": {"api_key": "gateway-only-secret"}}},
        images=["sandbox:test"],
        engine=engine,
        resource_limits={"memory_mib": 2048, "pids": 512, "cpus": 4},
    )
    return broker, engine


@pytest.mark.unit
def test_broker_runsc_runtime_uses_runsc_and_exposes_v1_fields(tmp_path) -> None:
    broker, engine = _make_broker(tmp_path, runtimes={"runc": {"path": "runc"}, "runsc": {"path": "runsc"}})
    view = broker.create(_request(runtime="runsc", container_resources={"cpus": 2}))

    assert view["runtime"] == "runsc"
    assert view["backend_type"] == "docker_runsc"
    assert view["isolation_level"] == "runsc"
    assert view["handle_id"] == view["resources"]["task"]

    task_container = engine.resources[view["resources"]["task"]]["Config"]
    host_cfg = task_container["HostConfig"]
    assert host_cfg["Runtime"] == "runsc"
    assert host_cfg["CapDrop"] == ["ALL"]
    assert host_cfg["SecurityOpt"] == ["no-new-privileges"]
    env = dict(item.split("=", 1) for item in task_container["Env"])
    assert env["GOMAXPROCS"] == "2"
    assert env["MAKEFLAGS"] == "-j2"
    assert env["UV_CONCURRENCY"] == "2"


@pytest.mark.unit
def test_broker_runsc_missing_runsc_refuses_fallback(tmp_path) -> None:
    broker, engine = _make_broker(tmp_path, runtimes={"runc": {"path": "runc"}})
    with pytest.raises(SandboxUnavailableError, match="runsc"):
        broker.create(_request(runtime="runsc"))

    # Also catchable via SandboxError and performs zero container creates.
    with pytest.raises(SandboxError):
        broker.create(_request(execution_id="exec-v1-2", runtime="runsc"))
    assert not [call for call in engine.calls if call[0] == "POST" and "create" in call[1]]


@pytest.mark.unit
def test_broker_default_runc_tier_omits_runsc_and_rejects_invalid_runtime(tmp_path) -> None:
    broker, engine = _make_broker(tmp_path, runtimes={"runc": {"path": "runc"}})
    view = broker.create(_request())
    assert view["runtime"] == "runc"
    assert view["backend_type"] == "docker_runc"
    assert view["isolation_level"] == "runc"
    task_container = engine.resources[view["resources"]["task"]]["Config"]
    assert "Runtime" not in task_container["HostConfig"]
    env = dict(item.split("=", 1) for item in task_container["Env"])
    assert env["GOMAXPROCS"] == "4"

    with pytest.raises(ValueError, match="runtime"):
        broker.create(_request(execution_id="exec-bad", runtime="os_light"))


@pytest.mark.unit
def test_broker_sandbox_hook_preserves_runtime_and_hardened_host_config(tmp_path) -> None:
    broker, engine = _make_broker(tmp_path, runtimes={"runc": {"path": "runc"}, "runsc": {"path": "runsc"}})
    view = broker.create(_request(sandbox_hook=True, runtime="runsc", container_resources={"cpus": 2}))

    assert set(view["resources"]) == {"task"}
    assert view["runtime"] == "runsc"
    task_cfg = engine.resources[view["resources"]["task"]]["Config"]
    host_cfg = task_cfg["HostConfig"]
    assert host_cfg["Runtime"] == "runsc"
    assert host_cfg["NetworkMode"] == "none"
    assert host_cfg["ReadonlyRootfs"] is True
    assert host_cfg["Tmpfs"] == {"/tmp": "rw,noexec,nosuid,nodev,size=16m"}
    assert host_cfg["CapDrop"] == ["ALL"]
    assert host_cfg["SecurityOpt"] == ["no-new-privileges"]
    env = dict(item.split("=", 1) for item in task_cfg["Env"])
    assert "OPENAI_API_KEY" not in env
    assert env["GOMAXPROCS"] == "2"


@pytest.mark.unit
def test_broker_delegates_delete_kill_and_force_cleanup(tmp_path) -> None:
    broker, engine = _make_broker(tmp_path)

    view = broker.create(_request(sandbox_hook=True, runtime="runc"))
    task_id = view["resources"]["task"]
    engine.resources[task_id]["State"] = {"Status": "running", "Running": True}

    calls: list[tuple[str, str]] = []
    orig_json = engine.json
    orig_request = engine.request

    def spy_json(method, path, body=None):
        calls.append((method, path))
        res = orig_json(method, path, body)
        if method == "POST" and path.endswith("/kill"):
            engine.resources[task_id]["State"] = {"Status": "exited", "Running": False}
        return res

    def spy_request(method, path, body=None, **kwargs):
        calls.append((method, path))
        return orig_request(method, path, body, **kwargs)

    engine.json = spy_json
    engine.request = spy_request
    deleted = broker.delete("run-v1", "exec-v1")
    assert deleted["cleanup_confirmed"] is True
    assert any(m == "POST" and p.endswith(f"/containers/{task_id}/kill") for m, p in calls)
    assert any(m == "DELETE" and f"/containers/{task_id}?force=1&v=1" == p for m, p in calls)
