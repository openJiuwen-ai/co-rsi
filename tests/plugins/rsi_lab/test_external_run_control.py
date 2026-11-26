# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""External requests must bind and control the actual immutable Docker identity."""

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.support.paths import PROJECT


@pytest.fixture
def external(tmp_path, monkeypatch):
    tools = PROJECT / "plugins/rsi-lab/tools"
    spec = importlib.util.spec_from_file_location("external_run_api", tools / "rsi_lab_api.py")
    api = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(api)
    core = api.load_core()
    core._PROCESSES.clear()
    core._PIPELINES.clear()
    core._STOPPING.clear()
    core._CONTAINER_CACHE.clear()
    core._OVERVIEW_CACHE.clear()
    root = tmp_path / "platform"
    for part in ("src/corsi", "examples", "library"):
        (root / part).mkdir(parents=True)
    source = tmp_path / "archive"
    (source / "runtime").mkdir(parents=True)
    identity = dict(run_id="external-run", config=dict(loop=dict(max_attempts=7)))
    data = json.dumps(identity).encode()
    relative = "runtime/" + hashlib.sha256(b"recipe:identity").hexdigest() + ".json"
    (source / relative).write_bytes(data)
    event = dict(
        run_id="external-run",
        record_id="identity",
        kind="runtime_recorded",
        occurred_at="2026-11-23T08:00:00+00:00",
        metadata=dict(key="recipe:identity"),
        artifacts=[dict(path=relative, sha256=hashlib.sha256(data).hexdigest())],
    )
    (source / "archive.jsonl").write_text(json.dumps(dict(sequence=1, event=event)) + "\n")
    containers = {
        "a" * 64: dict(
            Id="a" * 64,
            Name="/outside-lab",
            State=dict(Running=True, Status="running"),
            Config=dict(Image="offline-image", Cmd=["sleep", "600"]),
            Mounts=[],
        )
    }
    inspected_names = []

    def inspect(names):
        inspected_names.append(list(names))
        return [
            item
            for item in containers.values()
            if item["Id"] in names or item["Name"].lstrip("/") in names
        ]

    def copy(descriptor, target):
        shutil.copytree(source, target, dirs_exist_ok=True)
        return dict(success=True)

    monkeypatch.setattr(core, "_docker_bin", lambda: "docker")
    monkeypatch.setattr(core, "_inspect_controlled", inspect)
    monkeypatch.setattr(core, "_copy_container_run", copy)
    monkeypatch.setattr(core, "list_containers", lambda **kwargs: [])
    monkeypatch.setattr(core, "_volume_descriptors", lambda *args: [])

    def call(route="/api/adopt", method="POST", **values):
        return api.dispatch(method, route, body=dict(root=str(root), **values))

    return core, root, source, containers, inspected_names, call


def adopt(call, **kwargs):
    return call(name="demo", container="outside-lab", run_dir="/custom/run", **kwargs)


def test_adopt_api_list_detail_and_cold_gateway_use_original_id(external):
    core, root, source, containers, inspected, call = external
    assert not core.local_runs_dir(root).exists()
    result = adopt(call)
    assert result["success"] and result["container_id"] == "a" * 64
    assert result["execution"]["status"] == "running"
    # No process/thread registry is required after the request returns.
    core._PROCESSES.clear()
    core._PIPELINES.clear()
    runs = call("/api/runs", "GET")["runs"]
    assert [(row["name"], row["execution"]["status"]) for row in runs] == [("demo", "running")]
    detail = call("/api/run", "GET", name="demo")
    assert detail["success"] and detail["execution"]["status"] == "running"
    assert detail["phase"]["max_attempts"] == 7
    assert detail["container"]["run_dir"] == "/custom/run"
    # Replace the API/core import just as a new Gateway process would.
    spec = importlib.util.spec_from_file_location(
        "cold_external", PROJECT / "plugins/rsi-lab/tools/rsi_lab_core.py"
    )
    new = importlib.util.module_from_spec(spec)
    sys.modules[new.__name__] = new
    spec.loader.exec_module(new)
    new._docker_bin = lambda: "docker"
    new._inspect_controlled = core._inspect_controlled
    saved = new.read_jobs(root)["jobs"]["demo"]
    assert new.execution_state(root, "demo", saved)["status"] == "running"
    assert inspected[-1] == ["a" * 64]


def test_idempotency_conflicts_and_start_cannot_overwrite(external):
    core, root, source, containers, inspected, call = external
    assert adopt(call)["success"]
    before = core._jobs_path(root).read_bytes()
    assert adopt(call)["adopted"] is False
    assert core._jobs_path(root).read_bytes() == before
    assert (
        call(name="other", container="outside-lab", run_dir="/custom/run")["code"] == "RUN_CONFLICT"
    )
    assert (
        call(name="demo", container="outside-lab", run_dir="/different")["code"] == "RUN_CONFLICT"
    )
    assert (
        call("/api/start", name="demo", experiment="examples/anything.yaml")["code"]
        == "RUN_CONFLICT"
    )
    assert core._jobs_path(root).read_bytes() == before


def test_parallel_requests_preserve_other_jobs_and_same_binding_is_idempotent(external):
    core, root, _, containers, _, call = external
    containers["b" * 64] = dict(containers["a" * 64], Id="b" * 64, Name="/second")
    barrier = threading.Barrier(3)

    def submit(name, container):
        barrier.wait()
        return call(name=name, container=container, run_dir="/run")

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [
            pool.submit(submit, name, container)
            for name, container in [
                ("first", "outside-lab"),
                ("second", "second"),
                ("first", "outside-lab"),
            ]
        ]
        results = [future.result() for future in futures]
    assert all(item["success"] for item in results)
    assert sorted(item["adopted"] for item in results) == [False, True, True]
    assert set(json.loads(core._jobs_path(root).read_text())["jobs"]) == {"first", "second"}


def test_same_name_replacement_is_never_observed_or_controlled(external, monkeypatch):
    core, root, _, containers, inspected, call = external
    assert adopt(call)["success"]
    replacement = dict(containers.pop("a" * 64), Id="b" * 64)
    containers[replacement["Id"]] = replacement
    inspected.clear()
    assert call("/api/run", "GET", name="demo")["execution"]["status"] == "interrupted"
    commands = []
    monkeypatch.setattr(core, "_docker_text", lambda args, **kwargs: commands.append(args) or "ok")

    # Execute the background stop inline to observe its confirmed outcome.
    class InlineThread:
        def __init__(self, *, target, args, **kwargs):
            self.target, self.args = target, args

        def start(self):
            self.target(*self.args)

    monkeypatch.setattr(core.threading, "Thread", InlineThread)
    assert call("/api/stop", name="demo")["status"] == "stopping"
    assert core.read_jobs(root)["jobs"]["demo"]["status"] == "stopped"
    assert not any(cmd[0] == "stop" for cmd in commands)
    assert all(names == ["a" * 64] for names in inspected)
    assert replacement["State"]["Running"]


def test_sync_failure_does_not_hide_live_execution_and_daemon_error_is_unknown(
    external, monkeypatch
):
    core, _, _, _, _, call = external
    assert adopt(call)["success"]
    monkeypatch.setattr(
        core, "_copy_container_run", lambda *args: dict(success=False, error="copy failed")
    )
    detail = call("/api/run", "GET", name="demo", refresh=True)
    assert detail["execution"]["status"] == "running" and detail["sync"]["sync_error"]

    def unavailable(names):
        raise core.LabError("EXECUTION_UNCERTAIN", "daemon unavailable")

    monkeypatch.setattr(core, "_inspect_controlled", unavailable)
    assert call("/api/run", "GET", name="demo")["execution"]["status"] == "unknown"
    assert call("/api/runs", "GET")["runs"][0]["execution"]["status"] == "unknown"


def test_delete_only_removes_owned_mirror_and_original_container(external, monkeypatch):
    core, root, _, containers, _, call = external
    assert adopt(call)["success"]
    assert call("/api/delete", name="demo", dry_run=True)["code"] == "RUN_ACTIVE"
    containers["a" * 64]["State"]["Running"] = False
    source = core.local_runs_dir(root) / "demo"
    source.mkdir()
    (source / "keep.txt").write_text("external source")
    commands = []
    monkeypatch.setattr(core, "_docker_text", lambda args, **kwargs: commands.append(args) or "ok")
    plan = call("/api/delete", name="demo", dry_run=True)["plan"]
    assert plan["host"] is None and plan["volume"] is None
    assert call("/api/delete", name="demo", confirm=True)["success"]
    assert commands == [["rm", "a" * 64]]
    assert (source / "keep.txt").read_text() == "external source"
    assert core.read_jobs(root)["jobs"] == {}


def test_resume_preserves_adopted_id_and_directory(external, monkeypatch):
    core, root, _, containers, _, call = external
    item = containers["a" * 64]
    item["State"]["Running"] = False
    item["Config"]["Cmd"] = ["corsi", "run", "--run-dir", "/custom/run"]
    assert adopt(call)["success"]
    monkeypatch.setattr(core, "_inspect_containers", lambda names: [item])
    commands = []
    monkeypatch.setattr(
        core, "_launch_pipeline", lambda root, name, planned: commands.extend(planned)
    )
    result = call("/api/resume", name="demo", dry_run=False, confirm=True)
    assert result["success"], result
    saved = core.read_jobs(root)["jobs"]["demo"]
    assert saved["source"] == "adopted" and saved["container_run_dir"] == "/custom/run"
    assert saved["container_id"] == "a" * 64
    assert commands[0]["argv"][-1] == "a" * 64


@pytest.mark.skipif(
    not os.environ.get("CORSI_LAB_ADOPT_TEST_IMAGE"),
    reason="Set CORSI_LAB_ADOPT_TEST_IMAGE for real Docker adoption",
)
def test_real_docker_adopt_stop_and_delete_preserve_external_volume(external, monkeypatch):
    core, root, source, _, _, call = external
    monkeypatch.undo()  # Real Docker observation and copying; only unrelated discovery is excluded.
    monkeypatch.setattr(core, "list_containers", lambda **kwargs: [])
    monkeypatch.setattr(core, "_volume_descriptors", lambda *args: [])
    unique = uuid.uuid4().hex[:12]
    name, volume = "external-adopt-test-" + unique, "external-adopt-volume-" + unique
    directory = "/storage/run with space'and;punctuation"
    image = os.environ["CORSI_LAB_ADOPT_TEST_IMAGE"]

    def docker(*args, check=True):
        return subprocess.run(
            [core._docker_bin(), *args], capture_output=True, text=True, check=check, timeout=50
        )

    container_id = None
    try:
        docker("volume", "create", volume)
        container_id = docker(
            "run",
            "-d",
            "--network",
            "none",
            "--name",
            name,
            "--mount",
            f"type=volume,source={volume},target=/storage",
            "--entrypoint",
            "sleep",
            image,
            "600",
        ).stdout.strip()
        docker("exec", container_id, "mkdir", "-p", directory)
        docker("cp", str(source) + "/.", container_id + ":" + directory)
        result = call(name="docker-case", container=name, run_dir=directory)
        assert result["success"], result
        assert result["container_id"] == container_id
        assert result["execution"]["status"] == "running"
        assert call("/api/runs", "GET")["runs"][0]["execution"]["status"] == "running"
        detail = call("/api/run", "GET", name="docker-case", refresh=True)
        assert detail["success"] and detail["phase"]["max_attempts"] == 7
        assert not detail["sync"].get("sync_error"), detail["sync"]
        assert call("/api/stop", name="docker-case")["status"] == "stopping"
        until = time.monotonic() + 45
        while time.monotonic() < until:
            if core.read_jobs(root)["jobs"]["docker-case"]["status"] == "stopped":
                break
            time.sleep(0.1)
        assert core.read_jobs(root)["jobs"]["docker-case"]["status"] == "stopped"
        assert (
            docker("inspect", "--format", "{{.State.Running}}", container_id).stdout.strip()
            == "false"
        )
        assert call("/api/delete", name="docker-case", confirm=True)["success"]
        assert docker("volume", "inspect", "--format", "{{.Name}}", volume).stdout.strip() == volume
    finally:
        if container_id:
            docker("rm", "-f", container_id, check=False)
        docker("volume", "rm", volume, check=False)
