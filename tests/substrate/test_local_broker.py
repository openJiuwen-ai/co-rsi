# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Host-side Docker endpoint selection and diagnostic behavior."""

import csv
import json

import pytest

from corsi.substrate.sandbox import local_broker


@pytest.mark.parametrize(
    "platform,endpoint,operating_system,mount",
    [
        ("win32", "npipe:////./pipe/dockerDesktopLinuxEngine", "Docker Desktop", "/var/run/docker.sock"),
        ("darwin", "unix:///Users/person/.docker/run/docker.sock", "Docker Desktop", "/var/run/docker.sock"),
        ("linux", "unix:///home/person/.docker/desktop/docker.sock", "Docker Desktop", "/var/run/docker.sock"),
        ("linux", "unix:///run/user/1000/docker.sock", "Ubuntu", "/run/user/1000/docker.sock"),
    ],
)
def test_broker_socket_depends_on_daemon_not_host_transport(
    monkeypatch, platform, endpoint, operating_system, mount
):
    monkeypatch.setattr(local_broker.sys, "platform", platform)
    monkeypatch.setenv("DOCKER_HOST", "ssh://unused")
    monkeypatch.setenv("DOCKER_CONTEXT", "selected")
    calls = []

    def docker(*args):
        calls.append(args[0])
        if args[0] == "context":
            return endpoint
        return json.dumps(dict(
            ID="same-engine", OSType="linux", Architecture="aarch64",
            OperatingSystem=operating_system,
        ))

    monkeypatch.setattr(local_broker, "docker", docker)
    assert local_broker.engine() == ("same-engine", "linux/arm64", mount)
    assert calls == ["context", "info"]


def test_remote_and_windows_engine_are_diagnosed_separately(monkeypatch):
    monkeypatch.setattr(local_broker.sys, "platform", "win32")
    monkeypatch.delenv("DOCKER_CONTEXT", raising=False)
    monkeypatch.setenv("DOCKER_HOST", "ssh://engine")
    monkeypatch.setattr(local_broker, "docker", lambda *_: pytest.fail("must not contact remote Engine"))
    with pytest.raises(RuntimeError, match="remote Engine"):
        local_broker.engine()

    monkeypatch.setenv("DOCKER_HOST", "npipe:////./pipe/docker_engine")
    monkeypatch.setattr(local_broker, "docker", lambda *_: json.dumps(dict(
        ID="windows-engine", OSType="windows", Architecture="x86_64",
    )))
    with pytest.raises(RuntimeError, match="Switch Docker Desktop to Linux containers"):
        local_broker.engine()


def test_broker_mount_preserves_native_path_and_readonly():
    path = r"C:\Users\本地 用户\路径,含逗号"
    mount = local_broker.bind_mount(path, "/run/corsi-broker", readonly=True)
    assert next(csv.reader([mount])) == [
        "type=bind", "source=" + path, "target=/run/corsi-broker", "readonly",
    ]


def test_waiting_broker_lock_can_cancel_without_affecting_owner(tmp_path):
    with local_broker.locked(tmp_path, lambda: False):
        waiting = iter([False, True])
        with pytest.raises(InterruptedError, match="cancelled"):
            with local_broker.locked(tmp_path, lambda: next(waiting)):
                pytest.fail("contender obtained held lock")
    with local_broker.locked(tmp_path, lambda: False):
        assert (tmp_path / "prepare.lock").exists()


def test_broker_prepare_lock_is_released_on_process_exit(tmp_path):
    import subprocess
    import sys

    subprocess.run(
        [
            sys.executable, "-c",
            "import os, sys; from filelock import lock_descriptor;"
            "f = open(sys.argv[1], 'ab');"
            "os._exit(0 if lock_descriptor(f.fileno(), blocking=False) else 1)",
            str(tmp_path / "prepare.lock"),
        ],
        check=True,
        timeout=10,
    )
    with local_broker.locked(tmp_path, lambda: False):
        assert (tmp_path / "prepare.lock").is_file()


@pytest.mark.parametrize("probe", [True, False])
@pytest.mark.parametrize("unsafe", ["directory", "auth", "policy.json", "link"])
def test_existing_broker_rejects_unsafe_credentials(tmp_path, monkeypatch, unsafe, probe):
    import hashlib
    import hmac
    import os

    if os.name != "posix":
        pytest.skip("POSIX credential modes and links")
    root = tmp_path / "broker 私有目录"
    root.mkdir(mode=0o700)
    monkeypatch.setenv("CORSI_RUNTIME_DIR", str(root))
    key = "test-identity"
    (root / "identity.key").write_text(key, encoding="utf-8")
    (root / "identity.key").chmod(0o600)
    identity = hmac.new(key.encode(), json.dumps(["engine", "image", {}, {}]).encode(),
                        hashlib.sha256).hexdigest()
    credentials = root / identity
    credentials.mkdir(mode=0o700)
    for name in ("auth", "policy.json"):
        (credentials / name).touch(mode=0o600)
    if unsafe == "directory":
        credentials.chmod(0o755)
    elif unsafe == "link":
        (credentials / "auth").unlink()
        (credentials / "auth").symlink_to(root / "identity.key")
    else:
        (credentials / unsafe).chmod(0o644)
    monkeypatch.setattr(local_broker, "engine", lambda: ("engine", "linux/arm64", "/dev/socket"))
    monkeypatch.setattr(local_broker, "source_root", lambda: None)
    monkeypatch.setattr(local_broker, "image", lambda *_args, **_kwargs: "image")
    monkeypatch.setattr(local_broker, "owned_container", lambda *_: {
        "Image": "image",
        "State": {"Status": "running" if probe else "created", "Running": probe},
        "NetworkSettings": {"Ports": {"8081/tcp": [{"HostIp": "127.0.0.1", "HostPort": "8080"}]}},
    })
    monkeypatch.setattr(local_broker, "BrokerClient", lambda *_: pytest.fail("Unsafe credential read"))
    monkeypatch.setattr(local_broker, "docker", lambda *_: pytest.fail("Unsafe Broker start"))
    pinned = None if probe else dict(engine="engine", broker_image="image", images={},
                                     source=None, identity=identity)
    with pytest.raises(RuntimeError, match="must be private"):
        local_broker.prepare([], set(), {}, pinned=pinned, probe=probe)
    assert (root / "prepare.lock").exists() is not probe


def test_probe_rejects_dangling_identity_key(tmp_path, monkeypatch):
    if local_broker.sys.platform == "win32":
        pytest.skip("POSIX credential links")
    root = tmp_path / "broker"
    root.mkdir(mode=0o700)
    (root / "identity.key").symlink_to(root / "missing")
    monkeypatch.setenv("CORSI_RUNTIME_DIR", str(root))
    monkeypatch.setattr(local_broker, "engine", lambda: ("engine", "linux/arm64", "/dev/socket"))
    monkeypatch.setattr(local_broker, "source_root", lambda: None)
    monkeypatch.setattr(local_broker, "image", lambda *_args, **_kwargs: "image")
    with pytest.raises(RuntimeError, match="must be private"):
        local_broker.prepare([], set(), {}, probe=True)
    assert not (root / "prepare.lock").exists()
