# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""External requests must bind and control the actual immutable Docker identity."""

import importlib.util
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from tests.support.paths import PROJECT
from tests.support.rsi_lab import external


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

    def docker_bin():
        return "docker"

    new._docker_bin = docker_bin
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

    operations = (("first", "outside-lab"), ("second", "second"), ("first", "outside-lab"))
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(submit, name, container) for name, container in operations]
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
    monkeypatch.setattr(core, "docker_text", lambda args, **kwargs: commands.append(args) or "ok")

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
    monkeypatch.setattr(core, "docker_text", lambda args, **kwargs: commands.append(args) or "ok")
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
        core, "launch_pipeline", lambda root, name, planned: commands.extend(planned)
    )
    result = call("/api/resume", name="demo", dry_run=False, confirm=True)
    assert result["success"], result
    saved = core.read_jobs(root)["jobs"]["demo"]
    assert saved["source"] == "adopted" and saved["container_run_dir"] == "/custom/run"
    assert saved["container_id"] == "a" * 64
    assert commands[0]["argv"][-1] == "a" * 64
