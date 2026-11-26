# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Lab management contracts, independently authored committed-record fixtures."""

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from tests.support.paths import PROJECT

PLUGIN = PROJECT / "plugins/rsi-lab"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def lab(tmp_path, monkeypatch):
    api = load("lab_api_test", PLUGIN / "tools/rsi_lab_api.py")
    core = api.load_core()
    core._PROCESSES.clear()
    core._PIPELINES.clear()
    core._CONTAINER_CACHE.clear()
    for part in ("src/corsi", "examples", "library"):
        (tmp_path / part).mkdir(parents=True)
    monkeypatch.setattr(core, "_container_index", lambda root: {})
    monkeypatch.setattr(core, "_docker_bin", lambda: None)
    return api, core, tmp_path


class RecordBuilder:
    def __init__(self, directory):
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)
        self.sequence = 0

    def fact(self, kind, **fields):
        self.sequence += 1
        event = dict(
            run_id="experiment",
            record_id=f"record-{self.sequence}",
            kind=kind,
            occurred_at=f"2026-11-17T10:00:{self.sequence % 60:02d}+00:00",
            **fields,
        )
        with (self.directory / "archive.jsonl").open("a") as handle:
            handle.write(json.dumps(dict(sequence=self.sequence, event=event)) + "\n")
        return event

    def reference(self, value, path=None):
        data = json.dumps(value).encode()
        path = path or f"runtime/{hashlib.sha256(data).hexdigest()}.json"
        target = self.directory / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return dict(path=path, sha256=hashlib.sha256(data).hexdigest())

    def runtime(self, key, value):
        return self.fact(
            "runtime_recorded", metadata=dict(key=key), artifacts=[self.reference(value)]
        )

    def observe(self, identity, kind, **fields):
        target = self.directory / "observability/events-00000000.jsonl"
        target.parent.mkdir(exist_ok=True)
        with target.open("a") as handle:
            handle.write(
                json.dumps(
                    dict(
                        run_id="experiment",
                        record_id=identity,
                        kind=kind,
                        occurred_at="2026-11-17T11:00:00+00:00",
                        **fields,
                    )
                )
                + "\n"
            )

    def call(self, name, terminal=False):
        self.runtime(f"call:{name}:identity", dict(stage="diagnose", role="diagnose"))
        self.runtime(f"call:{name}:attempt", dict(attempt_id="attempt-1"))
        self.runtime(f"{name}:start:0", dict(execution_id=f"worker-{name}", started_at=1))
        if terminal:
            self.runtime(f"call:{name}:terminal", dict(status="completed", value="A result"))
            self.fact(
                "call_result",
                call_id=name,
                attempt_id="attempt-1",
                status="completed",
                metadata=dict(stage="diagnose"),
            )


def test_event_api_uses_valid_run_identity_after_malformed_first_line(lab):
    api, _, root = lab
    run = RecordBuilder(root / "local_runs/example/run")
    archive = run.directory / "archive.jsonl"
    archive.write_bytes(b"[]\n")
    expected = run.fact("attempt_started")

    query = dict(root=str(root), name="example", limit=1)
    first = api.dispatch("GET", "/api/events", query)
    assert first["success"], first
    assert first["events"] == []
    assert first["gap"] and first["has_more"]
    assert first["cursor"]["run_id"] == expected["run_id"]
    assert first["cursor"]["offset"] == len(b"[]\n")

    last = api.dispatch("GET", "/api/events", dict(query, cursor=json.dumps(first["cursor"])))
    assert last["success"], last
    assert last["events"] == [expected]
    assert last["cursor"]["offset"] == archive.stat().st_size
    assert not last["gap"] and not last["has_more"]


@pytest.mark.parametrize("stream", ["archive", "observations"])
def test_event_page_skips_unhashable_record_id_and_advances(lab, stream):
    _, core, root = lab
    run = RecordBuilder(root / "local_runs/example/run")
    initial = run.fact("attempt_started")
    if stream == "archive":
        path = run.directory / "archive.jsonl"
    else:
        path = run.directory / "observability/events-00000000.jsonl"
        path.parent.mkdir()
    bad = dict(run_id="experiment", record_id=["invalid"], kind="worker_ready")
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(dict(event=bad) if stream == "archive" else bad) + "\n")
        next_offset = handle.tell()
    if stream == "archive":
        expected_id = run.fact("recovery_recorded")["record_id"]
    else:
        expected_id = "valid-observation"
        run.observe(expected_id, "worker_ready")

    first = core.records.page(run.directory, stream=stream, limit=2 if stream == "archive" else 1)
    assert first["gap"] and first["has_more"]
    assert first["events"] == ([initial] if stream == "archive" else [])
    assert first["cursor"]["offset"] == next_offset

    last = core.records.page(run.directory, stream=stream, cursor=first["cursor"])
    assert [event["record_id"] for event in last["events"]] == [expected_id]
    assert last["cursor"]["offset"] == path.stat().st_size
    assert not last["gap"] and not last["has_more"]


def test_same_stage_calls_survive_interruption_and_result_is_not_log_text(lab):
    api, core, root = lab
    run = RecordBuilder(root / "local_runs/example/run")
    run.fact("attempt_started", attempt_id="attempt-1")
    run.call("A", terminal=True)
    run.call("B")
    run.observe("b-active", "execution_dispatch", call_id="B", execution_id="worker-B")
    log = run.directory / "logs/runtime.log"
    log.parent.mkdir()
    log.write_text('{"event":"run_entered"}\n{"event":"run_left"}\n')
    discontinued = "searchqa/jiuwenswarm-pilot.yaml"
    assert not (root / "experiments" / discontinued).exists()
    core._save_jobs(root, dict(jobs=dict(example=dict(status="stopped", experiment=discontinued))))
    detail = api.dispatch("GET", "/api/run", dict(root=str(root), name="example"))
    assert detail["success"]
    assert detail["experiment_status"] == "unfinished"
    assert detail["execution"]["status"] == "stopped"
    calls = {c["call_id"]: c for c in detail["calls"]}
    assert calls["A"]["status"] == "completed"
    assert calls["B"]["status"] == "interrupted"
    assert calls["B"]["workers"][0]["execution_id"] == "worker-B"
    assert detail["resume_available"]
    assert detail["result"] is None
    run.runtime("run:finished", dict(status="completed", reason="attempt_limit"))
    final = core.describe_run(root, "example")
    assert final["status"] == "stopped"
    assert final["execution"]["status"] == "stopped"
    assert not final["resume_available"]
    assert {c["call_id"] for c in final["calls"]} == {"A", "B"}


def test_run_display_waits_for_exit_and_final_usage(lab, monkeypatch):
    _, core, root = lab
    name = "example"
    run = RecordBuilder(root / "local_runs/example/run")
    run.runtime("run:finished", dict(status="completed", reason="attempt_limit"))
    states = {"running": True}
    monkeypatch.setattr(core, "_docker_bin", lambda: "docker")
    monkeypatch.setattr(core, "_merge_container_rows", lambda root, rows, _: rows)

    def inspect(names):
        if states.get("error"):
            raise OSError("daemon unavailable")
        return [
            dict(Name="/rsi-step-example-run", State=dict(
                Running=states["running"], Status="running" if states["running"] else "exited",
                ExitCode=0,
            ))
        ]

    monkeypatch.setattr(core, "_inspect_controlled", inspect)
    core._save_jobs(root, dict(jobs={name: dict(status="running", started_at="start")}))

    def detail(status, tokens):
        result = core.describe_run(root, name)
        row = core.discover_runs(root)[0]
        assert row["status"] == result["status"] == status
        assert row["tokens"] == result["usage"]["display_tokens"] == tokens
        return result

    detail("running", None)
    states["error"] = True
    assert "daemon unavailable" in detail("running", None)["status_detail"]
    states.update(error=False, running=False)
    for count, expected in ((0, 0), (17, 0)):
        run.fact("usage_recorded", artifacts=[run.reference(dict(
            context=dict(run_id="experiment"), call_id=f"model-{count}", call_count=1,
            usage=dict(known_tokens=count, complete=True),
        ))])
        detail("completed", expected)
    core._RUN_DISPLAY.clear()  # A new Gateway reloads the terminal usage snapshot.
    detail("completed", 0)
    broken = dict(error="归档不可读")
    status, observation, usage = core._run_display_state(
        root, name, dict(started_at="start"), broken, dict(status="exited")
    )
    assert (status, observation["error"], usage["display_tokens"]) == ("completed", "归档不可读", 0)
    states["error"] = True
    assert "daemon unavailable" in detail("completed", 0)["status_detail"]


def test_normal_exit_with_no_metered_calls_is_completed(lab):
    _, core, root = lab
    run = RecordBuilder(root / "local_runs/example/run")
    run.runtime("run:finished", dict(reason="attempt_limit"))
    core._save_jobs(root, dict(jobs=dict(example=dict(
        host=True, status="completed", exit_code=0, started_at="start",
    ))))

    row = core.discover_runs(root)[0]
    detail = core.describe_run(root, "example")
    assert row["status"] == detail["status"] == "completed"
    assert row["tokens"] is detail["usage"]["display_tokens"] is None
    assert core._read_json(core._terminal_display_path(root, "example"))["finalized"] is True


def test_terminal_usage_retries_failed_reads_and_freezes_post_exit_snapshot(lab, monkeypatch):
    _, core, root = lab
    name = "example"
    run = RecordBuilder(root / "local_runs/example/run")
    run.runtime("run:finished", dict(reason="attempt_limit"))
    job = dict(status="running", started_at="start")
    core._save_jobs(root, dict(jobs={name: job}))
    monkeypatch.setattr(core, "_merge_container_rows", lambda root, rows, _: rows)
    observed_exit = False
    usage = dict(known_tokens=12, errors=["missing artifact"])

    def observe(*args, **kwargs):
        nonlocal observed_exit
        observed_exit = True
        return dict(status="exited")

    def read(_):
        assert observed_exit
        return dict(result=dict(reason="attempt_limit"), usage=usage)

    monkeypatch.setattr(core, "execution_state", observe)
    monkeypatch.setattr(core, "_quick_run_state", read)
    first = core.discover_runs(root)[0]
    assert (first["status"], first["tokens"], first["sync_error"]) == (
        "unknown", 12, "missing artifact",
    )
    path = core._terminal_display_path(root, name)
    assert not path.exists()

    observed_exit = False
    usage = dict(known_tokens=24)
    second = core.discover_runs(root)[0]
    assert (second["status"], second["tokens"], second["sync_error"]) == ("completed", 24, None)
    assert path.is_file()
    core._RUN_DISPLAY.clear()
    usage = dict(known_tokens=48)
    assert core.discover_runs(root)[0]["tokens"] == 24


def test_exited_container_refreshes_mirror_before_freezing_usage(lab, monkeypatch):
    _, core, root = lab
    name = "example"
    descriptor = dict(container="container", run_name=name)
    mirror = core.container_mirror_root(root) / name
    run = RecordBuilder(mirror / "run")
    run.runtime("run:finished", dict(reason="attempt_limit"))

    def metered(call_id):
        run.fact("usage_recorded", artifacts=[run.reference(dict(
            context=dict(run_id="experiment"), call_id=call_id, call_count=1,
            usage=dict(known_tokens=12, complete=True),
        ))])

    metered("first")
    monkeypatch.setattr(core, "_merge_container_rows", lambda *args: [dict(
        name=name, run_root=str(mirror), run_dir=str(run.directory),
        container="container", _container_descriptor=descriptor,
    )])
    monkeypatch.setattr(core, "execution_state", lambda *args, **kwargs: dict(status="exited"))
    attempts = []

    def sync(platform, container, *, force=False):
        assert container == descriptor and force
        attempts.append(force)
        if len(attempts) == 1:
            return dict(success=False, error="copy failed")
        metered("last")
        return dict(success=True)

    monkeypatch.setattr(core, "sync_container_run", sync)
    path = core._terminal_display_path(root, name)
    core._write_json(path, dict(
        generation="experiment", status="completed", usage=dict(display_tokens=12),
    ))
    first = core.discover_runs(root)[0]
    assert (first["status"], first["tokens"], first["sync_error"]) == (
        "unknown", 12, "copy failed",
    )
    assert "finalized" not in core._read_json(path)
    second = core.discover_runs(root)[0]
    assert (second["status"], second["tokens"], second["sync_error"]) == ("completed", 24, None)
    assert core._read_json(path)["finalized"] is True
    assert core.discover_runs(root)[0]["tokens"] == 24
    assert len(attempts) == 2


def test_adopted_exit_and_history_require_confirmed_exit_code(lab, monkeypatch):
    _, core, root = lab
    monkeypatch.setattr(core, "_docker_bin", lambda: "docker")
    monkeypatch.setattr(core, "_inspect_controlled", lambda names: [
        dict(Id="container", State=dict(Status="exited", Running=False, ExitCode=0))
    ])
    adopted = dict(source="adopted", status="interrupted", container_id="container")
    observed = core.execution_state(root, "adopted", adopted)
    assert observed["status"] == "exited"
    archive = dict(result={"reason": "attempt_limit"}, usage=dict(known_tokens=0, complete=True))
    status, _, usage = core._run_display_state(root, "adopted", adopted, archive, observed)
    assert status == "completed" and usage["display_tokens"] == 0
    historical = dict(status="completed", host=True)
    assert core.execution_state(root, "historical", historical)["status"] == "unknown"
    historical["exit_code"] = 0
    assert core.execution_state(root, "historical", historical)["status"] == "exited"


def test_formal_usage_only_deduplicates_and_unknown_is_not_zero(lab):
    _, core, root = lab
    run = RecordBuilder(root / "run")
    run.fact("attempt_started", attempt_id="1")
    usage = dict(
        call_id="model-1",
        context=dict(run_id="experiment"),
        call_count=1,
        usage=dict(known_tokens=17, complete=True),
        model="test",
    )
    ref = run.reference(usage, "usage/committed.json")
    run.fact("usage_recorded", artifacts=[ref])
    run.fact("usage_recorded", artifacts=[ref])
    run.reference(
        dict(usage, call_id="uncommitted", usage=dict(known_tokens=999)), "usage/orphan.json"
    )
    for _ in range(3):
        saved = core._usage_summary(run.directory)
        assert (saved["known_tokens"], saved["calls"], saved["files"]) == (17, 1, 1)
        assert saved["complete"]
    unknown = dict(
        usage,
        call_id="unknown",
        call_count=None,
        metering="none",
        usage=dict(known_tokens=0, complete=False),
    )
    run.fact("usage_recorded", artifacts=[run.reference(unknown)])
    saved = core._usage_summary(run.directory)
    assert not saved["complete"]
    assert saved["known_tokens"] == 17
    assert saved["unknown_call_counts"] == 1
    assert saved["unmetered"] == 1


def test_tampered_reference_is_incomplete(lab):
    _, core, root = lab
    run = RecordBuilder(root / "run")
    event = run.runtime("run:finished", dict(status="completed"))
    usage = run.reference(dict(
        context=dict(run_id="experiment"), call_id="model-1", call_count=1,
        usage=dict(known_tokens=1, complete=True),
    ))
    run.fact("usage_recorded", artifacts=[usage])
    before = core._quick_run_state(run.directory)
    assert before["result"]["status"] == "completed"
    assert before["usage"]["known_tokens"] == 1

    (run.directory / event["artifacts"][0]["path"]).write_text('{"status":"changed"}')
    (run.directory / usage["path"]).write_text("{}")
    supplement = run.directory / "logs/native-usage.json"
    supplement.parent.mkdir(exist_ok=True)
    supplement.write_text("[]")
    for projection in (core._read_archive, core._quick_run_state):
        saved = projection(run.directory)
        assert saved["result"] is None
        assert "digest mismatch" in saved["error"]
        assert saved["usage"]["known_tokens"] == 0
        assert any("digest mismatch" in error for error in saved["usage"]["errors"])
        assert any("JSON object" in error for error in saved["usage"]["errors"])


def test_stop_intent_survives_late_pipeline_failure(lab):
    _, core, root = lab
    core._save_jobs(root, dict(jobs=dict(example=dict(status="stopping"))))
    core._job_update(root, "example", status="failed", error="exit 137", finished_at="later")
    saved = core.read_jobs(root)["jobs"]["example"]
    assert saved["status"] == "stopping"
    assert "error" not in saved
    core._job_update(root, "example", status="stopped", finished_at="confirmed")
    core._job_update(root, "example", status="completed", current_step="run")
    assert core.read_jobs(root)["jobs"]["example"]["status"] == "stopped"


def test_restart_rediscovery_uses_docker_not_stale_job(lab, monkeypatch):
    _, core, root = lab
    monkeypatch.setattr(core, "_docker_bin", lambda: "docker")
    observed = []

    def inspect(argv, **kwargs):
        observed.extend(argv)
        return subprocess.CompletedProcess(argv, 0, '[{"State":{"Running":true}}]', "")

    monkeypatch.setattr(core.subprocess, "run", inspect)
    assert core.execution_state(root, "example", dict(status="failed"))["status"] == "running"
    assert "rsi-step-example-run" in observed
    monkeypatch.setattr(
        core.subprocess,
        "run",
        lambda argv, **kw: subprocess.CompletedProcess(argv, 1, "[]", "daemon unavailable"),
    )
    assert core.execution_state(root, "example", dict(status="running"))["status"] == "unknown"


def test_sync_failure_preserves_mirror_and_last_success(lab, monkeypatch):
    _, core, root = lab
    mirror = core.container_mirror_root(root) / "example"
    run = RecordBuilder(mirror / "run")
    run.call("A", terminal=True)
    core._write_mirror_meta(mirror, dict(source="container"))
    before = (run.directory / "archive.jsonl").read_bytes()
    stamp = core._read_mirror_meta(mirror)["refreshed_at"]

    def fail(container, target):
        target.mkdir(parents=True)
        (target / "archive.jsonl").write_text("partial")
        return dict(success=False, error="offline")

    monkeypatch.setattr(core, "_copy_container_run", fail)
    response = core.sync_container_run(root, dict(run_name="example"), force=True)
    assert not response["success"]
    assert (run.directory / "archive.jsonl").read_bytes() == before
    assert core._read_mirror_meta(mirror)["refreshed_at"] == stamp
    assert core._read_mirror_meta(mirror)["sync_error"] == "offline"
    assert not core.sync_container_run(root, dict(run_name="example"))["success"]


def test_resume_uses_run_only_and_original_launch_configuration(lab, monkeypatch):
    api, core, root = lab
    run = RecordBuilder(root / "local_runs/example/run")
    run.call("A", terminal=True)
    core._save_jobs(
        root,
        dict(
            jobs=dict(
                example=dict(
                    status="stopped", experiment="original.yaml", image="frozen", env_file=None
                )
            )
        ),
    )
    submitted = []
    monkeypatch.setattr(
        core, "start_run", lambda root, payload: submitted.append(payload) or dict(success=True)
    )
    result = api.dispatch(
        "POST",
        "/api/resume",
        body=dict(
            root=str(root), name="example", dry_run=False, confirm=True, experiment="override.yaml"
        ),
    )
    assert result["success"]
    assert submitted[0]["steps"] == ["run"]
    assert submitted[0]["experiment"] == "original.yaml"
    assert submitted[0]["image"] == "frozen"


def test_compare_preserves_test_completeness_gate_boundary_and_unknown_usage(lab):
    _, core, root = lab
    for name in ("a", "b"):
        run = RecordBuilder(root / f"local_runs/{name}/run")
        for identity, purpose, complete, score in (
            ("parent:parent-gate", "gate", True, 1),
            ("gate", "gate", True, 0.5),
            ("probe", "train_probe", True, 1),
            ("test", "test", False, 0.8),
        ):
            run.fact(
                "evaluation_recorded",
                evaluation_id=identity,
                purpose=purpose,
                metrics=dict(score=score),
                metadata=dict(complete=complete, coverage=1),
            )
    compared = core.compare_runs(root, ["a", "b"])
    assert len(compared["runs"]) == 2
    for row in compared["runs"]:
        assert row["test"] is None
        assert row["tokens"] is None
        assert row["usage_incomplete"]
        assert [e["id"] for e in row["val_series"]] == ["gate"]


def test_run_list_uses_committed_events_and_batches_container_inspection(lab, monkeypatch):
    _, core, root = lab
    first = RecordBuilder(core.local_runs_dir(root) / "first/run")
    second = RecordBuilder(core.local_runs_dir(root) / "second/run")
    first.call("diagnosis", terminal=True)
    first.fact(
        "evaluation_recorded", purpose="gate", metrics={"score": 0.5}, metadata={"complete": True}
    )
    first.runtime("run:finished", {"status": "completed", "reason": "attempt_limit"})
    second.fact("attempt_started", attempt_id="a")
    core._save_jobs(
        root,
        dict(
            jobs={
                name: dict(status="running", containers={"run": name + "-container"})
                for name in ("first", "second")
            }
        ),
    )
    monkeypatch.setattr(core, "_merge_container_rows", lambda root, rows, _: rows)
    monkeypatch.setattr(core, "_docker_bin", lambda: "docker")
    inspections = []

    def inspect(names):
        inspections.append(names)
        return [dict(Name="/second-container", State={"Running": True})]

    monkeypatch.setattr(core, "_inspect_controlled", inspect)
    monkeypatch.setattr(
        core.records, "summary", lambda _: {"usage": {}}
    )
    read_artifact = core.records.artifact
    reads = []

    def artifact(path, ref):
        reads.append(ref)
        return read_artifact(path, ref)

    monkeypatch.setattr(core.records, "artifact", artifact)
    runs = {row["name"]: row for row in core.discover_runs(root)}
    assert inspections == [["first-container", "second-container"]]
    assert runs["first"]["status"] == "failed" and runs["second"]["status"] == "running"
    assert core._quick_run_state(first.directory)["evaluations"][0]["split"] == "val"
    assert len(reads) == 2  # The index is cached. Each query rechecks the formal artifact.
    second.runtime("run:finished", {"status": "completed", "reason": "attempt_limit"})
    assert core._quick_run_state(second.directory)["status"] == "completed"


def test_lab_concurrency_overrides_preserve_other_template_limits(lab, monkeypatch):
    _, core, root = lab
    monkeypatch.setattr(core, "_check_yaml_schema", lambda root, path: {})
    (root / "examples/base.yaml").write_text(
        "name: base\nloop:\n  concurrency:\n    max_operator_calls: 3\n    max_active_workers: 4\n"
    )
    output = core.create_experiment(
        root, dict(name="configured", base="examples/base.yaml", max_active_workers=2)
    )
    config = core.resolve_experiment(root, output["path"])["config"]
    assert config["loop"]["concurrency"] == dict(max_operator_calls=3, max_active_workers=2)
    with pytest.raises(core.LabError, match="正整数"):
        core.create_experiment(
            root, dict(name="invalid", base="examples/base.yaml", max_operator_calls=True)
        )


def test_lab_catalog_import_and_method_configs_use_user_workspace(lab):
    _, core, root = lab
    project = PLUGIN.parents[1]
    for folder in ("examples", "src", "library", "experiments", "config"):
        shutil.copytree(
            project / folder,
            root / folder,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    base = "examples/searchqa_harness/searchqa.yaml"
    examples = [row for row in core.list_experiments(root) if row["origin"] == "example"]
    assert {row["path"] for row in examples} == {
        base,
        *(f"examples/hello_world/{name}.yaml" for name in ("codex", "dsh", "pi", "claude", "jiuwenswarm")),
    }
    assert all(row["origin"] == "example" for row in examples)
    for alias in (
        "searchqa/baseline.yaml",
        "builtin:searchqa/baseline.yaml",
        "examples/searchqa_harness/baseline.yaml",
    ):
        assert core.resolve_experiment(root, alias)["config"]["loop"]["max_attempts"] == 0
        planned = core.start_run(root, dict(run_name="legacy-baseline", experiment=alias))
        commands = planned["commands"]
        assert "builtin:searchqa/baseline.yaml" in commands[0]["argv"]
        assert "evaluate" in commands[-1]["argv"]

    new_baseline = core.create_experiment(root, dict(
        base=base, action="preview-yaml", name="new-baseline", training_mode="attempts",
        max_attempts=0,
    ))
    expanded = yaml.safe_load(new_baseline["content"])
    assert expanded["loop"]["max_attempts"] == 0 and expanded["training"] is None
    assert expanded["orchestrator"]["use"] == "evaluation"

    with pytest.raises(core.LabError, match="schema_version.*expected 3"):
        core.import_experiment_template(
            root,
            dict(
                filename="old.yaml",
                content="extends: evolution.yaml\nname: imported\n",
            ),
        )
    imported = core.import_experiment_template(
        root,
        dict(
            filename="custom.yaml",
            content=(root / base).read_text(),
        ),
    )
    assert imported["template"].startswith(core.WORKSPACE_CONFIGS.as_posix() + "/imports/")
    options = dict(
        base=imported["template"],
        name="prompt-only",
        method="ahe",
        training_mode="attempts",
        max_attempts=1,
        editable_paths=["prompts/system.md"],
    )
    generated = core.create_experiment(root, options)
    assert generated["path"] == (core.WORKSPACE_CONFIGS / "generated/prompt-only.yaml").as_posix()
    assert core.create_experiment(root, options)["path"] == generated["path"]
    assert core._check_yaml_schema(root, root / generated["path"])["editable"] == [
        "prompts/system.md"
    ]
    assert (root / base).read_bytes() == (project / base).read_bytes()
    with pytest.raises(core.LabError, match="已有同名配置"):
        core.create_experiment(root, {**options, "max_attempts": 2})
    assert {row["path"] for row in core.list_experiments(root) if row["origin"] == "workspace"} == {
        imported["template"],
        generated["path"],
    }


def test_import_v2_template_with_local_fragments_rejects_unsupported_schema_version(lab):
    api, core, root = lab
    for directory in ("src", "library", "config"):
        shutil.copytree(
            PROJECT / directory,
            root / directory,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    fragments = root / core.WORKSPACE_CONFIGS / "fragments"
    fragments.mkdir(parents=True)
    fixtures = PROJECT / "tests/fixtures/experiment-composition"
    shutil.copy2(fixtures / "datasets/sampled/searchqa.yaml", fragments / "dataset.yaml")
    shutil.copy2(fixtures / "methods/component.yaml", fragments / "method.yaml")
    imports = root / core.WORKSPACE_CONFIGS / "imports"
    harness = root / "src/corsi/agents/miniagent/miniagent-runtime.yaml"
    config = dict(
        schema_version=2,
        name="imported-v2",
        mode="baseline",
        harness=os.path.relpath(harness, imports),
        dataset="../fragments/dataset.yaml",
        method="../fragments/method.yaml",
    )
    payload = dict(action="import-template", filename="custom.yaml", content=json.dumps(config))

    result = api.dispatch("POST", "/api/experiment", body=payload, default_root=str(root))
    assert not result["success"]
    assert result["code"] == "EXPERIMENT_SCHEMA"
    assert "schema_version: expected 3, got 2" in result["error"]
    assert not list(imports.glob("*.yaml"))


@pytest.mark.parametrize("role", ["harness", "dataset", "method"])
def test_import_v2_template_rejects_reference_outside_config_area(lab, role):
    api, core, root = lab
    config = dict(
        schema_version=2,
        name="outside",
        mode="baseline",
        harness="harness.yaml",
        dataset="dataset.yaml",
        method="method.yaml",
    )
    imports = root / core.WORKSPACE_CONFIGS / "imports"
    outside = root / "outside.yaml"
    outside.write_text("{}")
    config[role] = os.path.relpath(outside, imports)
    payload = dict(action="import-template", filename="custom.yaml", content=json.dumps(config))

    result = api.dispatch("POST", "/api/experiment", body=payload, default_root=str(root))
    assert result == {
        "success": False,
        "code": "YAML_PARENT",
        "error": f"{role} 须使用平台配置目录内的相对路径",
    }
    assert not imports.exists()


def test_paper_recipe_from_workspace_launches_host_cli_and_rejects_binding_changes(
    lab, monkeypatch
):
    _, core, root = lab
    template = core.PAPER_TEMPLATE
    shutil.copytree(PLUGIN.parents[1] / template.parent, root / template.parent)
    python = root / ".venv/bin/python"
    python.parent.mkdir(parents=True)
    python.touch()
    monkeypatch.setattr(core.shutil, "which", lambda binary: binary)
    options = dict(
        base=template.as_posix(),
        optimization_object="artifact",
        name="paper",
        max_attempts=1,
        paper_model="worker",
        paper_endpoint="http://127.0.0.1:9999/v1",
    )
    generated = core.create_experiment(root, options)
    assert core.create_experiment(root, options)["path"] == generated["path"]
    yaml = root / generated["path"]
    value, _ = core.load_mapping(yaml)
    assert (yaml.parent / value["target"]["source"]).resolve() == root / template.parent / "case-0"
    assert value["scope"]["editable"] == ["main.tex", "sections/*.tex"]
    start = dict(experiment=generated["path"], run_name="paper", dry_run=True)
    steps = core.start_run(root, start)["commands"]
    assert [step["step"] for step in steps] == ["init", "run"]
    assert all(step["host"] and "docker" not in step["argv"] for step in steps)
    assert "--audit-final" in steps[1]["argv"]
    assert str(yaml) in steps[0]["argv"]
    assert not (core.local_runs_dir(root) / "paper").exists()

    value["target"]["adapter"]["module"] = "arbitrary_component"
    yaml.write_text(core._yaml_module().safe_dump(value))
    with pytest.raises(core.LabError, match="论文配置只能调整"):
        core.start_run(root, start)


def test_dataset_candidate_config_is_applied_to_workspace(lab):
    api, core, root = lab
    dataset = api._dataset_module()
    slug = "demo"
    job_id = "f" * 32
    job = core.lab_state_dir(root) / "dataset-imports" / job_id
    stage = dataset._platform(job)
    directory = dataset._dataset_dir(core, slug)
    baseline = directory / "baseline.yaml"
    target = stage / baseline
    target.parent.mkdir(parents=True)
    target.write_text("name: demo\nbenchmark: {name: demo}\n")
    core._write_json(job / "baseline.json", {})
    core._write_json(
        job / "changes.json", dataset._candidate_changes(core, stage, {}, baseline.as_posix(), slug)
    )
    core._write_json(
        job / "status.json", dict(status="review", slug=slug, experiment=baseline.as_posix())
    )
    assert dataset.apply(core, root, job_id)["status"] == "applied"
    assert (root / baseline).read_bytes() == target.read_bytes()
    assert [entry["path"] for entry in core.list_experiments(root)] == [baseline.as_posix()]
    assert not (root / "examples" / slug).exists()


def _dataset_import_workspace(root, mapping_fallback):
    for name in ("corsi-adapter", "corsi-experiment"):
        skill = root / ".agents" / "skills" / name / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("# Fixture skill")
    references = (
        "src/corsi/adapters/benchmarks/registry.py",
        "src/corsi/adapters/benchmarks/searchqa/data.py",
        "examples/searchqa_harness/searchqa.yaml",
    )
    for reference in references:
        path = root / reference
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PROJECT / reference, path)

    if mapping_fallback:
        runtime = root / "src/corsi/agents/miniagent/miniagent-runtime.yaml"
        runtime.parent.mkdir(parents=True)
        runtime.write_text("{}")
        local = root / "questions.json"
        local.write_text('[{"question": "fixture question"}]')
        staged_source = local.name
    else:
        local = root / "custom-data"
        local.mkdir()
        (local / "questions.txt").write_text("fixture question")
        staged_source = "questions.txt"
    return local, staged_source, references


@pytest.mark.parametrize("exit_code, expected_status", [(0, "review"), (1, "failed")])
@pytest.mark.parametrize("mapping_fallback", [False, True], ids=["direct", "after-mapping"])
def test_custom_dataset_import_dispatches_staged_request(
    lab,
    monkeypatch,
    exit_code,
    expected_status,
    mapping_fallback,
):
    api, core, root = lab
    dataset = api._dataset_module()
    executables = {"docker": "/fixture/docker", "node": "/fixture/node"}
    lookups = set()

    def which(command):
        lookups.add(command)
        assert command in executables, f"Unexpected executable lookup: {command!r}"
        return executables[command]

    monkeypatch.setattr(dataset, "shutil", SimpleNamespace(**(vars(shutil) | {"which": which})))

    class ImmediateThread:
        def __init__(self, *, target, args, **_options):
            self.target = target
            self.args = args

        def start(self):
            self.target(*self.args)

    monkeypatch.setattr(dataset, "threading", SimpleNamespace(Thread=ImmediateThread))
    local, staged_source, references = _dataset_import_workspace(root, mapping_fallback)
    target = core.WORKSPACE_CONFIGS / "datasets/custom_fixture"
    notes = "需要自定义评分"
    calls = []

    def run_agent(argv, **_options):
        node, script, action, port, job_dir = argv
        assert (node, Path(script)) == (executables["node"], PLUGIN / "tools/rsi_lab_native.cjs")
        calls.append((port, action))
        job_root = Path(job_dir)
        workspace = job_root / "workspace"
        request = (job_root / "request.txt").read_text()
        if mapping_fallback and action == "run":
            assert "## 映射要求" in request
            assert '"question"' in request
            (root / "mapping-request.txt").write_text(request)
            (workspace / "import-plan.json").write_text('{"custom":true}')
            return subprocess.CompletedProcess(argv, 0)
        assert all(f"## {section}" in request for section in ("任务", "可修改范围", "验证", "交付"))
        for reference in references:
            assert reference in request
            assert (workspace / reference).is_file()
        assert ".agents/skills/corsi-adapter/SKILL.md" in request
        assert "src/corsi/adapters/benchmarks/custom_fixture/" in request
        _, input_heading, input_data = request.partition("\n## 输入数据\n")
        assert input_heading, "WorkSwarm 请求缺少输入数据章节"
        assert json.loads(input_data) == {
            "dataset_id": "custom_fixture",
            "source": (target / "data").as_posix(),
            "requirements": notes,
        }
        assert "fixture question" in (workspace / target / "data" / staged_source).read_text()
        if not exit_code:
            (workspace / target / "baseline.yaml").write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "benchmark": {"name": "custom_fixture"},
                    }
                )
            )
        return subprocess.CompletedProcess(argv, exit_code)

    validated = []

    def validate(core, staged, job_root, relative, local_source, attempt):
        validated.append((relative, local_source, attempt))

    monkeypatch.setattr(
        dataset, "subprocess", SimpleNamespace(**(vars(subprocess) | {"run": run_agent}))
    )
    monkeypatch.setattr(dataset, "_validate_candidate", validate)
    result = api.dispatch(
        "POST",
        "/api/dataset-import",
        body={
            "slug": "custom_fixture",
            "source": str(local),
            "notes": notes,
        },
        default_root=str(root),
        gateway_port=19123,
    )

    assert result.get("status") == expected_status, result.get("error")
    assert lookups == {"docker", "node"}
    expected_calls = (
        [("19123", "run"), ("19123", "repair")] if mapping_fallback else [("19123", "run")]
    )
    assert calls == expected_calls
    assert not (root / target).exists()
    if exit_code:
        assert "WorkSwarm 原生任务未正常结束" in result["error"]
        assert validated == []
    else:
        assert validated == [((target / "baseline.yaml").as_posix(), local, 0)]
        assert (target / "baseline.yaml").as_posix() in result["files"]


def test_dataset_import_packages_registered_benchmark_and_grades(lab, monkeypatch):
    api, core, root = lab
    dataset = api._dataset_module()
    project = PLUGIN.parents[1]
    workspace = root / "checkout"
    for part in ("src", "examples", "library", "config"):
        shutil.copytree(
            project / part, workspace / part, ignore=shutil.ignore_patterns("__pycache__")
        )
    shutil.copy2(project / "pyproject.toml", workspace)
    source = root / "sums.json"
    answers = ["2", "4", "6"]
    source.write_text(
        json.dumps(
            [{"question": f"{n}+{n}", "answer": answer} for n, answer in enumerate(answers, 1)]
        )
    )
    job = core.lab_state_dir(workspace) / "dataset-imports" / ("d" * 32)
    job.mkdir(parents=True)
    slug = "fixture_sums"
    relative = (dataset._dataset_dir(core, slug) / "baseline.yaml").as_posix()
    core._write_json(job / "status.json", dict(status="running", slug=slug, experiment=relative))

    def supply_mapping(job_root, port, *, action):
        core._write_json(
            job_root / "workspace/import-plan.json",
            dict(
                train=1,
                validation=1,
                test=1,
                seed=17,
                score="exact",
                rows=[],
                prompt={"Question": ["row", "question"]},
                answer=["row", "answer"],
            ),
        )
        return 0

    def command(checkout, *args):
        env = dict(
            os.environ,
            PYTHONPATH=os.pathsep.join((str(checkout / "src"), str(checkout))),
            OPENAI_API_KEY="offline-dataset-validation",
            OPENAI_BASE_URL="http://127.0.0.1:1",
            MODEL_NAME="offline-dataset-model",
            XDG_CONFIG_HOME=str(root / "user-config"),
        )
        result = subprocess.run(
            [sys.executable, *args],
            cwd=checkout,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert result.returncode == 0, result.stderr or result.stdout
        return result.stdout

    def validate(core, staged, job_root, relative, local, attempt):
        assert local
        command(
            staged,
            "-m",
            "corsi",
            "prepare",
            "--config",
            relative,
            "--output",
            str(root / "prepared"),
            "--offline",
            "--format",
            "json",
        )

    monkeypatch.setattr(dataset, "launch_native_chat", supply_mapping)
    monkeypatch.setattr(dataset, "_validate_candidate", validate)
    dataset._run(
        core, workspace, job, project / ".agents/skills", slug, str(source), source, "", 19000
    )
    status = dataset.status(core, workspace, job.name)
    assert status["status"] == "review", status.get("error")
    assert dataset.apply(core, workspace, job.name)["status"] == "applied"

    benchmarks = workspace / "src/corsi/adapters/benchmarks"
    assert {p.name for p in (benchmarks / slug).iterdir()} == {
        "__init__.py",
        "data.py",
        "benchmark.py",
    }
    assert not (benchmarks / f"{slug}.py").exists()
    assert not (benchmarks / f"{slug}_data.py").exists()
    plan = json.loads(
        command(workspace, "-m", "corsi", "agent", "plan", "--config", relative, "--format", "json")
    )
    assert plan["status"] == "planned"
    baseline = workspace / relative
    flat = json.loads(baseline.read_text())
    assert flat["schema_version"] == 3 and flat["mode"] == "baseline"
    assert not {"extends", "dataset", "method", "harness"} & flat.keys()
    assert not baseline.with_name("dataset.yaml").exists()

    command(
        workspace,
        "-c",
        """
from importlib import import_module
from pathlib import Path
import sys
from corsi.adapters.benchmarks.registry import benchmark
from corsi.substrate.evaluation.evaluator import Task
from corsi.substrate.preparation import PreparationContext

root = Path(sys.argv[1])
entry = benchmark("fixture_sums")
assert entry.data == "corsi.adapters.benchmarks.fixture_sums.data"
assert entry.definition()["directory"] == str(Path.cwd() / sys.argv[2] / "data")
config = entry.adapter({})
assert config["module"] == "corsi.adapters.benchmarks.fixture_sums.benchmark"
cls = getattr(import_module(config["module"]), config["name"])
options = cls.normalize_config(config["config"], base_dir=root / "input")
prepared = cls.prepare(options, PreparationContext(root, "grading", "fixture", None))
grade = cls.from_runtime(options, dict(prepared, directory=str(root)))
assert {row["split"] for row in prepared["tasks"]} == {"train", "val", "test"}
answers = ["2", "4", "6"]
for row in prepared["tasks"]:
    task = Task(**row)
    answer = answers[int(task.task_id)]
    assert "expected" not in task.public_input
    output = dict(task_id=task.task_id, content_id=task.content_id, repetition=task.repetition,
                  answer=answer, external_usage_complete=True, usage={"total_tokens": 0})
    assert grade.grade(task, dict(status="completed", output=output), timeout=1)["scores"]["correct"] == 1
    output["answer"] = "wrong"
    assert grade.grade(task, dict(status="completed", output=output), timeout=1)["scores"]["correct"] == 0
""",
        str(root / "prepared"),
        str(Path(relative).parent),
    )


def test_gateway_client_does_not_forward_service_shutdown_to_container(lab, monkeypatch):
    _, core, root = lab
    for part in ("config", "tools"):
        (root / part).mkdir()
    monkeypatch.setattr(core, "_image_python", lambda image: "/opt/corsi-env/bin/python")
    (root / "examples/base.yaml").touch()
    (root / "src/corsi/run").mkdir()
    (root / "src/corsi/run/experiment_run.py").touch()
    commands = core.build_pipeline(root, "example", "examples/base.yaml", "test", None)
    assert all("--sig-proxy=false" in command["argv"] for command in commands)
    calls = []

    class Process:
        pass

    monkeypatch.setattr(
        core.subprocess, "Popen", lambda argv, **kwargs: calls.append(kwargs) or Process()
    )
    core._start_step("example", ["docker", "run"], root / "step.log")
    assert calls[0]["start_new_session"] is True


def test_stop_waits_for_docker_exit_before_publishing_stopped(lab, monkeypatch):
    _, core, root = lab
    core._STOPPING.clear()
    core._save_jobs(root, dict(jobs=dict(example=dict(status="running"))))
    entered, release = threading.Event(), threading.Event()
    running = True
    monkeypatch.setattr(core, "_docker_bin", lambda: "docker")
    monkeypatch.setattr(
        core, "_inspect_controlled", lambda names: [dict(State=dict(Running=running))]
    )

    def docker(args, **kwargs):
        nonlocal running
        if args[0] == "stop":
            entered.set()
            assert release.wait(5)
            running = False
        return "confirmed"

    monkeypatch.setattr(core, "_docker_text", docker)
    response = core.stop_run(root, "example")
    assert response["status"] == "stopping" and not response["stopped"]
    assert entered.wait(5)
    assert core.read_jobs(root)["jobs"]["example"]["status"] == "stopping"
    core._job_update(root, "example", status="failed", error="client exited")
    release.set()
    until = time.monotonic() + 5
    while core.read_jobs(root)["jobs"]["example"]["status"] != "stopped":
        assert time.monotonic() < until
        time.sleep(0.01)
    assert not running
    assert core.read_jobs(root)["jobs"]["example"]["error"] is None


@pytest.mark.parametrize(
    "entrypoint,command,expected",
    [
        (["/opt/corsi-env/bin/corsi"], ["run", "--resume", "--output", "/work/run"], True),
        (
            ["/opt/corsi-env/bin/corsi"],
            ["run", "--recipe", "/work/recipe.yaml", "--output", "/work/run"],
            False,
        ),
        (["/opt/corsi-env/bin/corsi"], ["run", "--run-dir", "/work/run"], True),
        (
            ["python", "-m", "corsi"],
            ["experiment", "run", "--output", "/work/experiment", "--resume"],
            True,
        ),
        (["python", "-m", "corsi"], ["experiment", "run", "--output", "/work/experiment"], False),
        (["echo"], ["corsi", "run"], False),
        (["sh", "-c"], ["corsi run --run-dir /work/run"], False),
    ],
)
def test_external_resume_requires_a_known_framework_run_entry(lab, entrypoint, command, expected):
    _, core, _ = lab
    assert (
        core._framework_run_entry(dict(Config=dict(Entrypoint=entrypoint, Cmd=command))) is expected
    )


@pytest.fixture
def scope_project(lab):
    import shutil

    api, core, root = lab
    project = PLUGIN.parents[1]
    for folder in ("src", "experiments", "library", "examples", "tools", "config"):
        shutil.copytree(
            project / folder,
            root / folder,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )

    agents = root / "src/corsi/agents"
    with (agents / "registry.py").open("a") as stream:
        stream.write("""
from dataclasses import replace

def _test_scope_inventory(profile):
    import os
    from corsi.agents.miniagent import benchmark_files
    assert not os.environ.get("CORSI_TEST_SCOPE_CATALOG"), "Catalog scanned the seed"
    return benchmark_files(profile)

HARNESSES["scope-fixture"] = replace(
    HARNESSES["miniagent"],
    instruction_file="prompts/lesson.md",
    evolution_profiles=("text",),
    resource_manifest="scope-fixture.yaml",
    resource_inventory="corsi.agents.registry:_test_scope_inventory",
)

HARNESSES["scope-unlisted"] = replace(HARNESSES["scope-fixture"], resource_inventory=None)

def _test_scope_incomplete_inventory(profile):
    return [path for path in _test_scope_inventory(profile) if path != "prompts/lesson.md"]

HARNESSES["scope-incomplete"] = replace(
    HARNESSES["scope-fixture"], resource_inventory="corsi.agents.registry:_test_scope_incomplete_inventory"
)
""")
    (agents / "scope-fixture.yaml").write_text("prompt: [prompts/lesson.md]\nskill: [skills/**]\n")
    resources = agents / "miniagent/resources"
    (resources / "prompts/lesson.md").write_text("Fixture instruction\n")
    for name in ("brief", "rank"):
        skill = resources / "skills/team" / name / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text(f"---\nname: {name}\ndescription: Fixture\n---\nFixture\n")

    scene = root / "experiments/searchqa"
    scene.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(
        project / "tests/fixtures/experiment-composition/jiuwenswarm-searchqa-pilot.yaml",
        scene / "_jiuwen-pilot.yaml",
    )
    (scene / "_scope-components.yaml").write_text(
        "prompt: [prompts/lesson.md]\nskill: [skills/team/**]\n"
    )
    (scene / "scope-fixture.yaml").write_text("""extends: ../../src/corsi/agents/miniagent/qa.yaml
name: scope-fixture
agent:
  backend: scope-fixture
  components_file: _scope-components.yaml
  worker: {max_turns: 1}
benchmark:
  name: searchqa
  source: skillopt2000
  scoring: skillopt_hard_f1
  seed: 42
  counts: {train: 2, val: 1, test: 1}
evolution:
  strategy: bounded_patch
  editable_components: [prompt, skill]
  readonly_components: []
""")
    (scene / "scope-modules.yaml").write_text("""extends: scope-fixture.yaml
name: scope-modules
evolution:
  modules:
    research: [skills/team/rank/SKILL.md]
    synthesis: [prompts/lesson.md]
""")
    for backend in ("scope-unlisted", "scope-incomplete"):
        (scene / f"{backend}.yaml").write_text(
            f"extends: scope-fixture.yaml\nname: {backend}\nagent:\n  backend: {backend}\n"
        )
    jiuwen_seed = agents / "jiuwenswarm/smoke/skills"
    for directory in ("compact", "nested/deep"):
        skill = jiuwen_seed / directory / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("Skill fixture\n")
    (scene / "jiuwen-skill-scope.yaml").write_text("""extends: _jiuwen-pilot.yaml
name: jiuwen-skill-scope
agent:
  resources: resources
  target: {prompt_profile: qa_skill_v1, allowed_tools: [read_file]}
  components: {skill: ["skills/*/SKILL.md"]}
evolution:
  editable_components: [skill]
  modules: {}
""")
    import yaml

    for name in ("nq", "searchqa"):
        fixtures = project / "tests/fixtures/experiment-composition/datasets"
        fragment = fixtures / ("local" if name == "nq" else "sampled") / f"{name}.yaml"
        benchmark = yaml.safe_load(fragment.read_text())["benchmark"]
        folder = root / "experiments" / name
        folder.mkdir(exist_ok=True)
        if name == "nq":
            for split, filename in benchmark["options"]["splits"].items():
                source = fragment.parent / filename
                shutil.copyfile(source, folder / source.name)
                benchmark["options"]["splits"][split] = str(folder / source.name)
        value = yaml.safe_load((root / "examples/searchqa_harness/searchqa.yaml").read_text())
        value.update(
            name=f"{name}-baseline",
            benchmark=benchmark,
            training=None,
            orchestrator=dict(use="evaluation", config={}, operators={}),
        )
        value["loop"]["max_attempts"] = 0
        value["mode"] = "baseline"
        (folder / "baseline.yaml").write_text(yaml.safe_dump(value))
    initial = root / "experiments/compare-flashrsi"
    initial.mkdir(exist_ok=True)
    benchmark = yaml.safe_load(
        (
            project / "tests/fixtures/experiment-composition/datasets/sampled/searchqa.yaml"
        ).read_text()
    )["benchmark"]
    (initial / "searchqa.yaml").write_text(
        yaml.safe_dump(
            dict(
                extends="../../src/corsi/agents/miniagent/qa-isolated.yaml",
                name="initial-baseline",
                benchmark=benchmark,
            )
        )
    )
    transfer = root / "experiments/transfer"
    transfer.mkdir(exist_ok=True)
    value = yaml.safe_load((root / "experiments/nq/baseline.yaml").read_text())
    value.update(
        name="transfer",
        mode="transfer",
        transfer_method="component",
        transfer_from="/work/miniagent/searchqa/component/run",
        transfer_resources=["prompt", "skill", "tool", "code", "config"],
    )
    (transfer / "test-searchqa-to-nq.yaml").write_text(yaml.safe_dump(value))
    fixture_paths = [
        *scene.glob("scope-*.yaml"),
        scene / "jiuwen-skill-scope.yaml",
        scene / "baseline.yaml",
        root / "experiments/nq/baseline.yaml",
        initial / "searchqa.yaml",
        transfer / "test-searchqa-to-nq.yaml",
    ]
    core._framework_json(
        root,
        """
import json, sys
from pathlib import Path
import yaml
from corsi.run.experiment import load_legacy_experiment
sys.path.insert(0, sys.argv[1])
from tests.support.experiment_fixture_builder import portable_experiment

paths = [Path(path) for path in json.load(sys.stdin)]
documents = {path: portable_experiment(load_legacy_experiment(path), path) for path in paths}
for path, document in documents.items():
    path.write_text(yaml.safe_dump(document))
print("{}")
""",
        PROJECT,
        payload=[str(path) for path in fixture_paths],
    )
    return api, core, root


def _scope_call(api, root, base, method="", action="scope", **fields):
    return api.dispatch(
        "POST",
        "/api/experiment",
        body=dict(root=str(root), base=base, method=method, action=action, **fields),
    )


def _planned_recipe(core, root, path):
    return core._framework_json(
        root,
        """
import json, sys
from corsi.run.experiment import plan_experiment
from corsi.agents.jiuwenswarm import environment
environment.load_environment = lambda directory: {
    "backend": "jiuwenswarm",
    "source_dir": directory,
    "python_executable": sys.executable,
}
print(json.dumps(plan_experiment(sys.argv[1], sys.argv[2])["recipe"]))
""",
        root / path,
        root / "not-prepared",
    )


def test_scope_catalog_does_not_expand_seeds_and_preserves_jiuwen_task_owner(
    scope_project, monkeypatch
):
    api, core, root = scope_project
    read_json = core._framework_json
    catalog_requests = []

    def observe(root_dir, script, *args, payload=None):
        if script == core._SCOPE_QUERY:
            catalog_requests.append(payload)
        return read_json(root_dir, script, *args, payload=payload)

    monkeypatch.setattr(core, "_framework_json", observe)
    with monkeypatch.context() as scope:
        scope.setenv("CORSI_TEST_SCOPE_CATALOG", "1")
        rows = {row["path"]: row for row in core.list_experiments(root)}
    assert len(catalog_requests) == 1
    assert all(not request["expand"] for request in catalog_requests[0])
    row = rows["experiments/searchqa/scope-fixture.yaml"]
    assert row["method_availability"]["ahe"]["available"]
    assert "files" not in row["scope"]
    assert row["scope"]["rules"] == [
        dict(path="prompts/lesson.md", component="prompt", modules=["prompt"]),
        dict(path="skills/team/**", component="skill", modules=["skill"]),
    ]
    base = "experiments/harness-method-comparison/jiuwenswarm-searchqa-component-prompt.yaml"
    args = dict(name="check-jiuwen", max_attempts=1, training_mode="attempts")
    info = _scope_call(api, root, base, "gepa")
    assert info["selection"]["rules"] == [
        dict(path="prompts/system.md", component="prompt", modules=["instructions"]),
    ]
    saved = _scope_call(api, root, base, "gepa", "save", **args)
    assert saved["success"], saved
    recipe = _planned_recipe(core, root, saved["path"])
    assert recipe["target"]["adapter"]["config"]["backend"] == "jiuwenswarm"
    assert recipe["worker"]["client"]["config"]["backend"] == "jiuwenswarm"
    assert recipe["scope"]["editable"] == ["prompts/system.md"]

    skill_template = "experiments/searchqa/jiuwen-skill-scope.yaml"
    row = rows[skill_template]
    assert not row["method_availability"]["gepa"]["available"]
    assert "指令文件" in row["method_availability"]["gepa"]["reason"]
    assert row["method_availability"]["ahe"]["available"]
    scope = _scope_call(api, root, skill_template, "ahe")["selection"]
    assert scope["rules"] == [dict(path="skills/*/SKILL.md", component="skill", modules=["skill"])]
    assert scope["files"] == [
        dict(path="skills/compact/SKILL.md", component="skill", modules=["skill"]),
        dict(path="skills/strict_output/SKILL.md", component="skill", modules=["skill"]),
    ]


def test_lab_generates_miniagent_editor_for_jiuwen_target(scope_project):
    api, core, root = scope_project
    base = "experiments/harness-method-comparison/jiuwenswarm-searchqa-component-prompt.yaml"
    args = dict(max_attempts=1, training_mode="attempts")
    ahe = _scope_call(
        api, root, base, "ahe", "save",
        **dict(args, name="check-jiuwen-ahe", editable_paths=["prompts/system.md"]),
    )
    assert ahe["success"], ahe
    recipe = _planned_recipe(core, root, ahe["path"])
    assert recipe["target"]["adapter"]["config"]["backend"] == "jiuwenswarm"
    worker = recipe["worker"]["client"]["config"]
    assert worker["backend"] == "miniagent" and worker["operations"] == ["ask", "edit"]
    assert worker["container_image"] == "corsi-corsi:latest"
    assert (worker["edit_max_turns"], worker["edit_timeout"]) == (30, 1200)


def test_lab_scope_preview_save_and_recipe_share_the_selected_skill(scope_project):
    import yaml

    api, core, root = scope_project
    base = "searchqa/scope-fixture.yaml"
    rank = "skills/team/rank/SKILL.md"
    brief = "skills/team/brief/SKILL.md"
    instruction = "prompts/lesson.md"

    fixed = _scope_call(api, root, base, "opro")["selection"]
    assert fixed["kind"] == "instruction"
    assert fixed["scope"]["editable"] == [instruction]
    choice = _scope_call(api, root, base, "ahe")["selection"]
    assert {entry["path"] for entry in choice["files"]} == {rank, brief, instruction}
    assert any(entry["path"] == "skills/team/**" for entry in choice["rules"])
    grouped = _scope_call(api, root, "searchqa/scope-modules.yaml", "ahe")["selection"]
    assert grouped["files"] == [
        dict(path=instruction, component="prompt", modules=["synthesis"]),
        dict(path=rank, component="skill", modules=["research"]),
    ]

    args = dict(name="check-scope", max_attempts=1, training_mode="attempts", editable_paths=[rank])
    preview = _scope_call(api, root, base, "ahe", "preview-yaml", **args)
    assert preview["success"], preview
    assert preview["surface"]["editable"] == [rank]
    assert not (root / "experiments/rsi-lab").exists()
    policy = yaml.safe_load(preview["content"])["evolution"]
    assert policy["editable_components"] == ["skill"]
    assert policy["modules"] == {"skill": [rank]}
    saved = _scope_call(api, root, base, "ahe", "save", **args)
    assert saved["success"], saved
    assert (root / saved["path"]).read_text() == preview["content"]
    recipe = _planned_recipe(core, root, saved["path"])
    assert recipe["scope"] == preview["surface"]
    assert recipe["orchestrator"]["operators"]["filter"]["config"]["required_entries"] == {}
    assert not (root / "not-prepared").exists()

    outside = "skills/main.md"
    for action in ("preview-yaml", "save"):
        rejected = _scope_call(
            api,
            root,
            base,
            "ahe",
            action,
            **{
                **args,
                "name": "denied",
                "editable_paths": [outside],
            },
        )
        assert rejected["code"] == "SCOPE_NOT_ALLOWED"
        assert outside in rejected["error"]
    assert not (root / "experiments/rsi-lab/denied.yaml").exists()

    inherited = _scope_call(
        api, root, base, "", "save", name="inherit-scope", max_attempts=1, training_mode="attempts"
    )
    assert inherited["success"], inherited
    assert yaml.safe_load(inherited["content"])["evolution"]["strategy"] == "bounded_patch"
    assert _planned_recipe(core, root, inherited["path"])["scope"]["editable"] == [
        instruction,
        "skills/team/**",
    ]


def _record_frozen_transfer_source(root):
    import yaml

    from corsi.adapters.shared.native_options import normalize_native
    from corsi.agents.components import backend_rules
    from corsi.agents.registry import harness
    from corsi.contracts.models import FileState
    from corsi.kernel.state.journal import Journal
    from corsi.run.experiment import plan_experiment
    from corsi.substrate.storage.archive import Archive
    from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot

    directory = root / "source-run"
    store = SnapshotStore(directory, FileRules(lambda _: True, "transfer-test"))
    resources = backend_rules(harness("miniagent"))
    initial = store.save(
        build_snapshot(
            {
                "prompts/system.md": FileState(b"Initial instruction\n"),
                "components.yaml": FileState(yaml.safe_dump(resources).encode()),
            }
        )
    )
    selected = store.save(
        build_snapshot(
            dict(initial.files, **{"prompts/system.md": FileState(b"Selected instruction\n")}),
            parent=initial,
        )
    )
    recipe = plan_experiment(root / "experiments/nq/baseline.yaml", root / "not-prepared")["recipe"]
    adapter = recipe["target"]["adapter"]
    adapter["config"] = normalize_native(adapter["config"], root)
    recipe["loop"]["budget"].update(currency="USD", cost_basis="estimate")
    journal = Journal(Archive(directory, "source-run", snapshots={"source-run": store}))
    journal.put("recipe:identity", dict(config=recipe))
    journal.put("recipe:root", dict(root_id=initial.snapshot_id))
    journal.put("run:finished", dict(reason="attempt_limit", selected_version=selected.snapshot_id))
    template = root / "experiments/transfer/test-searchqa-to-nq.yaml"
    config = yaml.safe_load(template.read_text())
    config["transfer_from"] = str(directory)
    template.write_text(yaml.safe_dump(config))
    return directory


def test_lab_flat_transfer_preserves_source_method_when_saved(scope_project, monkeypatch):
    import yaml

    api, core, root = scope_project
    base = "experiments/transfer/test-searchqa-to-nq.yaml"
    rows = {row["path"]: row for row in core.list_experiments(root)}
    assert rows[base]["scope"]["frozen_reason"] == "transfer"
    args = dict(name="composed-transfer", max_attempts=0, training_mode="attempts")
    preview = _scope_call(api, root, base, "", "preview-yaml", **args)
    assert preview["success"], preview
    saved = _scope_call(api, root, base, "", "save", **args)
    assert saved["success"] and saved["content"] == preview["content"]
    config = yaml.safe_load(saved["content"])
    assert config["schema_version"] == 3 and config["mode"] == "transfer"
    assert config["transfer_method"] == "component"
    assert _scope_call(api, root, saved["path"])["selection"]["scope"] == preview["surface"]
    monkeypatch.setattr(core, "_image_python", lambda _: "python")
    source = core.local_runs_dir(root) / "miniagent/searchqa/component/experiment"
    (source / "run").mkdir(parents=True)
    (source / "run/archive.jsonl").touch()
    run = core.start_run(root, {"run_name": "mount-source", "experiment": saved["path"]})
    prepare = run["commands"][0]["argv"]
    assert (
        f"type=bind,source={source},target=/work/miniagent/searchqa/component,readonly" in prepare
    )


def test_lab_saves_and_launches_migrated_baseline_in_evaluation_mode(scope_project, monkeypatch):
    import yaml

    api, core, root = scope_project
    monkeypatch.setattr(core, "_image_python", lambda image: "python")
    options = dict(name="composed-baseline", max_attempts=0, training_mode="attempts")
    saved = _scope_call(
        api,
        root,
        "experiments/nq/baseline.yaml",
        "",
        "save",
        **options,
    )
    assert saved["success"], saved
    assert yaml.safe_load(saved["content"])["mode"] == "baseline"
    assert not (root / "experiments/harness-method-comparison/harnesses/miniagent/nq.yaml").exists()
    launch = api.dispatch(
        "POST",
        "/api/start",
        body=dict(
            root=str(root),
            name=options["name"],
            experiment=saved["path"],
            dry_run=True,
        ),
    )
    assert launch["success"], launch
    argv = launch["commands"][1]["argv"]
    assert argv[argv.index("corsi") + 1] == "evaluate"
    assert "--resume" in argv and "--audit-final" not in argv


def test_research_ace_uses_its_own_policy_and_launched_config(scope_project, monkeypatch):
    import yaml

    api, core, root = scope_project
    monkeypatch.setattr(core, "_image_python", lambda _: "python")
    reference = "experiments/harness-method-comparison/miniagent-searchqa-ace-full.yaml"
    path = root / reference
    config = yaml.safe_load(path.read_text())
    config["orchestrator"]["config"]["batch_size"] = 13
    path.write_text(yaml.safe_dump(config))
    rows = {row["path"]: row for row in core.list_experiments(root)}
    row = rows[reference]
    assert row["research_group"] == "harness-method-comparison"
    assert row["method"] == "ace"
    assert row["counts"] == dict(train="all", val="all", test="all")
    assert row["max_attempts"] == config["loop"]["max_attempts"]
    assert row["token_limit"] == config["loop"]["budget"]["token_limit"]
    assert (
        rows["experiments/transfer/test-searchqa-to-nq.yaml"]["research_group"]
        == "transfer"
    )

    old = "experiments/harness-method-comparison/searchqa/methods/full/ace.yaml"
    launched = core.start_run(root, {"run_name": "ace-research", "experiment": old})
    assert launched["experiment"] == reference
    assert f"/opt/corsi/{reference}" in launched["commands"][0]["argv"]
    recipe = _planned_recipe(core, root, reference)
    assert recipe["scope"] == row["scope"]["scope"]
    assert recipe["orchestrator"]["config"]["batch_size"] == 13

    generic = "examples/searchqa_harness/searchqa.yaml"
    preview = _scope_call(
        api,
        root,
        generic,
        "ace",
        "preview-yaml",
        name="ace-default",
        max_attempts=3,
        training_mode="attempts",
    )
    assert preview["success"], preview
    assert yaml.safe_load(preview["content"])["orchestrator"]["config"]["batch_size"] == 8
    assert preview["effective"]["orchestrator_config"]["batch_size"] == 8
    assert set(preview["effective"]["operators"]) == {"rollout", "diagnose", "optimize", "filter"}
    assert preview["surface"]["editable"] == recipe["scope"]["editable"] == ["prompts/system.md"]

    reports = core.local_runs_dir(root) / "ace-research/experiment/reports"
    reports.mkdir(parents=True)
    (reports / "experiment.yaml").write_text(
        yaml.safe_dump(core.resolve_experiment(root, old)["config"])
    )
    core._save_jobs(
        root,
        dict(
            jobs={
                "ace-research": dict(
                    status="stopped",
                    experiment=old,
                    evaluate_only=False,
                )
            }
        ),
    )
    path.unlink()
    resumed = core.start_run(
        root,
        {
            "run_name": "ace-research",
            "experiment": old,
            "steps": ["run"],
        },
    )
    assert resumed["success"]
    (command,) = resumed["commands"]
    assert "--resume" in command["argv"] and "--config" not in command["argv"]


def test_lab_uses_explicit_native_experiment_bindings(scope_project):
    import yaml

    api, _, root = scope_project
    folder = root / "experiments/searchqa"
    document = yaml.safe_load((folder / "scope-fixture.yaml").read_text())
    recipe = yaml.safe_load((root / "library/recipes/gepa.yaml").read_text())
    document["orchestrator"] = recipe["orchestrator"]
    document["orchestrator"]["config"]["max_metric_calls"] = 21
    document.pop("training", None)
    document["evolution"] = dict(
        strategy="gepa",
        editable_components=["prompt"],
        readonly_components=[],
        modules=dict(instruction=["prompts/lesson.md"]),
    )
    (folder / "explicit-gepa.yaml").write_text(yaml.safe_dump(document))
    result = _scope_call(api, root, "searchqa/explicit-gepa.yaml")
    assert result["success"], result
    selected = result["selection"]
    assert selected["orchestrator_config"]["max_metric_calls"] == 21
    assert selected["operators"]["filter"].endswith(".GEPAMinibatchGuard")
    assert selected["scope"]["editable"] == ["prompts/lesson.md"]


@pytest.mark.parametrize("running", [True, False])
def test_run_listing_does_not_copy_adopted_archives(lab, monkeypatch, running):
    _, core, root = lab
    container = dict(run_name="owned", container="owned-container", source="adopted",
                     running=running, state="running" if running else "exited")
    monkeypatch.setattr(core, "_adopted_containers", lambda root: [container])
    monkeypatch.setattr(core, "list_containers", lambda **kw: [])
    monkeypatch.setattr(core, "_mirror_descriptors", lambda root: [])
    monkeypatch.setattr(core, "_volume_descriptors", lambda *args: [])
    def forbidden(*args, **kwargs):
        pytest.fail("List loading must not copy or fully parse Docker archives")
    monkeypatch.setattr(core, "sync_container_run", forbidden)
    monkeypatch.setattr(core, "_read_archive", forbidden)
    rows = core._merge_container_rows(root, [], False)
    assert rows[0]["name"] == "owned"
    assert rows[0]["live"] is running
    assert rows[0]["data_loaded"] is False
    assert rows[0]["status"] == ("running" if running else "stopped")



def test_catalog_cache_persists_and_force_refreshes(lab, monkeypatch):
    _, core, root = lab
    core._CATALOG_CACHE.clear()
    calls = []
    def build(root):
        calls.append(1)
        return dict(success=True, experiments=[dict(name=str(len(calls)))])
    monkeypatch.setattr(core, "_build_catalog", build)
    first = core.build_catalog(root)
    first["experiments"].clear()
    assert core.build_catalog(root)["experiments"][0]["name"] == "1"
    core._CATALOG_CACHE.clear()
    assert core.build_catalog(root)["catalog_cached"] is True
    assert len(calls) == 1
    assert core.build_catalog(root, force=True)["experiments"][0]["name"] == "2"


def test_stale_catalog_returns_while_single_refresh_runs(lab, monkeypatch):
    _, core, root = lab
    key = str(root.resolve())
    core._CATALOG_CACHE[key] = (0, dict(success=True, experiments=["old"]))
    started, release = threading.Event(), threading.Event()
    calls = []
    def build(root):
        calls.append(1)
        started.set()
        assert release.wait(5)
        return dict(success=True, experiments=["new"])
    monkeypatch.setattr(core, "_build_catalog", build)
    try:
        stale = core.build_catalog(root)
        assert stale["experiments"] == ["old"]
        assert stale["catalog_refreshing"] is True
        assert started.wait(2)
        assert core.build_catalog(root)["experiments"] == ["old"]
        event = core._CATALOG_LOADING[key]
    finally:
        release.set()
    assert event.wait(5)
    assert len(calls) == 1
    assert core.build_catalog(root)["experiments"] == ["new"]


def test_catalog_refresh_failure_preserves_last_success(lab, monkeypatch):
    _, core, root = lab
    core._CATALOG_CACHE[str(root.resolve())] = (time.monotonic(), dict(success=True, experiments=["old"]))
    def fail(root):
        raise RuntimeError("unavailable")
    monkeypatch.setattr(core, "_build_catalog", fail)
    with pytest.raises(RuntimeError):
        core.build_catalog(root, force=True)
    assert core.build_catalog(root)["experiments"] == ["old"]
    assert str(root.resolve()) not in core._CATALOG_LOADING



def test_light_detail_skips_inputs_and_caches_unchanged_archive(lab, monkeypatch):
    _, core, root = lab
    run = RecordBuilder(root / "run")
    event = run.runtime("call:attempt-0:optimize:identity", dict(input="large source" * 10000))
    run.call("attempt-0:optimize", terminal=True)
    calls = []
    original = core.records.artifact
    def read(directory, ref):
        calls.append(ref["path"])
        return original(directory, ref)
    monkeypatch.setattr(core.records, "artifact", read)
    first = core._read_archive(run.directory)
    assert event["artifacts"][0]["path"] not in calls
    assert "result" not in first["calls"][0]
    count = len(calls)
    first["calls"].clear()
    assert core._read_archive(run.directory)["calls"]
    assert len(calls) == count
    run.fact("attempt_started", attempt_id="new")
    assert "new" in core._read_archive(run.directory)["attempts"]
    assert len(calls) > count


@pytest.mark.parametrize("running", [True, False])
def test_unchanged_container_detail_does_not_recopy(lab, monkeypatch, running):
    _, core, root = lab
    monkeypatch.setattr(core, "_inspect_containers", lambda names: [dict(State=dict(Running=running, FinishedAt="finished-1"))])
    monkeypatch.setattr(core, "_container_revision", lambda container: "same-revision" if running else None)
    copied = []
    def copy(container, target):
        copied.append(1)
        run = RecordBuilder(target)
        run.call("A", terminal=True)
        return dict(success=True, mode="summary")
    monkeypatch.setattr(core, "_copy_container_run", copy)
    container = dict(run_name="example", container="owned", run_dir="/work/runs/example")
    assert core.sync_container_run(root, container)["success"]
    core._CONTAINER_CACHE.clear()  # prove content/state reuse, not just the five-second TTL
    assert core.sync_container_run(root, container)["cached"]
    assert len(copied) == 1
    core.sync_container_run(root, container, force=True)
    assert len(copied) == 2


def test_call_record_is_lazy_bounded_and_checks_archive_digest(lab):
    api, core, root = lab
    run = RecordBuilder(root / "local_runs/example/run")
    event = run.runtime("call:A:identity", dict(input="x" * 100000))
    core._read_archive(run.directory)  # no input in summary
    response = api.dispatch("GET", "/api/call-record", query=dict(root=str(root), name="example", call_id="A", max_bytes=100))
    assert response["success"] and response["has_more"]
    assert len(response["text"]) == 100 and response["next_offset"] == 100
    assert "尚未产生" in core.call_record(root, "example", "other")["text"]
    path = run.directory / event["artifacts"][0]["path"]
    path.write_text("tampered")
    with pytest.raises(ValueError, match="digest mismatch"):
        core.call_record(root, "example", "A")
    with pytest.raises(core.LabError):
        core.call_record(root, "example", "A", part="../../private")


def test_summary_transfer_excludes_large_inputs_and_agent_logs(lab):
    import io, tarfile
    _, core, root = lab
    run = RecordBuilder(root / "run")
    big = run.runtime("call:A:identity", dict(input="unneeded" * 10000))
    start_input = run.runtime("A:start:0", dict(request="source bytes" * 10000))
    run.runtime("call:A:terminal", dict(status="completed", value="result"))
    native = run.reference(dict(total_tokens=1), "executions/a/artifacts/native-usage.json")
    log = run.reference(dict(files=["large logs"]), "executions/a/artifacts/agentic-session.json")
    run.fact("runtime_recorded", call_id="A", metadata=dict(execution_id="a"), artifacts=[native, log])
    done = subprocess.run([sys.executable, "-c", core._summary_copy_program(), str(run.directory)], capture_output=True, check=True)
    with tarfile.open(fileobj=io.BytesIO(done.stdout)) as archive:
        names = archive.getnames()
    assert "archive.jsonl" in names and native["path"] in names
    assert big["artifacts"][0]["path"] not in names and log["path"] not in names
    assert start_input["artifacts"][0]["path"] not in names


@pytest.mark.parametrize("transport", ["exec", "volume", "cp"])
def test_checkpoint_copy_includes_snapshot_and_preparation(lab, monkeypatch, transport):
    from shutil import copyfile, copytree

    _, core, root = lab
    run = RecordBuilder(root / "source")
    snapshots = run.reference(dict(snapshot_id="root"), "snapshots/root.json")
    prepared = run.reference(dict(task_id="task"), "preparation/task.json")
    run.fact("checkpoint_committed")
    monkeypatch.setattr(core, "_docker_bin", lambda: "docker")
    run_process = subprocess.run

    def docker_run(command, **kwargs):
        if transport == "cp":
            assert command[1] == "cp"
            source = Path(command[2].removeprefix("source:"))
            destination = Path(command[3])
            if not source.exists():
                return subprocess.CompletedProcess(command, 1, stderr="missing optional path")
            if source.is_dir():
                copytree(source, destination, dirs_exist_ok=True)
            else:
                copyfile(source, destination)
            return subprocess.CompletedProcess(command, 0)
        if transport == "exec":
            assert command[:3] == ["docker", "exec", "source"]
        else:
            assert command[1:3] == ["run", "--rm"]
            assert any(arg.endswith(",readonly") for arg in command)
        program = command.index("-c")
        return run_process([sys.executable, *command[program:]], **kwargs)

    monkeypatch.setattr(core.subprocess, "run", docker_run)
    target = root / "import"
    result = core._copy_container_run(
        dict(container="source", running=transport == "exec", run_dir=str(run.directory),
             volume="/bind-mount" if transport == "cp" else "source-volume", image="source-image"),
        target, entries=("archive.jsonl", "snapshots", "preparation", "checkpoints"),
    )
    assert result["success"]
    assert result["mode"] == ("cp" if transport == "cp" else "checkpoint")
    assert (target / "archive.jsonl").read_bytes() == (run.directory / "archive.jsonl").read_bytes()
    for ref in (snapshots, prepared):
        assert (target / ref["path"]).read_bytes() == (run.directory / ref["path"]).read_bytes()


def test_overview_cache_survives_reload_and_returns_isolated_payload(lab, monkeypatch):
    _, core, root = lab
    calls = []
    def build(root, limit):
        calls.append(1)
        return dict(success=True, board=[dict(name="one")], counts=dict(running=1), total=1)
    monkeypatch.setattr(core, "_build_overview", build)
    core.overview(root, 5)["board"].clear()
    assert core.overview(root, 5)["board"][0]["name"] == "one"
    core._OVERVIEW_CACHE.clear()
    assert core.overview(root, 5)["overview_cached"]
    assert len(calls) == 1
    core._invalidate_overview(root)
    core.overview(root, 5)
    assert len(calls) == 2


def test_stale_overview_refreshes_once_and_cannot_restore_deleted_cache(lab, monkeypatch):
    _, core, root = lab
    key = (str(root.resolve()), 5)
    core._OVERVIEW_CACHE[key] = (0, dict(success=True, board=["old"], total=1))
    start, release = threading.Event(), threading.Event()
    calls = []
    def build(root, limit):
        calls.append(1)
        start.set()
        assert release.wait(5)
        return dict(success=True, board=["new"], total=1)
    monkeypatch.setattr(core, "_build_overview", build)
    try:
        value = core.overview(root, 5)
        assert value["board"] == ["old"] and value["overview_refreshing"]
        assert start.wait(2)
        assert core.overview(root, 5)["board"] == ["old"]
        refresh = core._OVERVIEW_LOADING[key]
        core._invalidate_overview(root)
    finally:
        release.set()
    assert refresh.result(timeout=5) is None
    assert len(calls) == 1
    assert key not in core._OVERVIEW_CACHE
    assert not (core.lab_state_dir(root) / "overview-cache-5.json").exists()


def test_failed_overview_refresh_returns_error_without_caching(lab, monkeypatch):
    _, core, root = lab
    def build(root, limit):
        return dict(success=True, board=[dict(error="mirror unavailable")], _sync_failed=True)

    monkeypatch.setattr(core, "_build_overview", build)
    assert core.overview(root, 5) == dict(success=True, board=[dict(error="mirror unavailable")])
    assert (str(root.resolve()), 5) not in core._OVERVIEW_CACHE
    assert not (core.lab_state_dir(root) / "overview-cache-5.json").exists()


def test_overview_config_reuses_unchanged_inputs_and_invalidates_edit(lab, monkeypatch):
    _, core, root = lab
    host = root / "local_runs/one"
    (host / "input").mkdir(parents=True)
    recipe = host / "input/recipe.yaml"
    recipe.write_text("first")
    calls = []
    monkeypatch.setattr(core, "_build_overview_config", lambda *a: calls.append(1) or dict(primary_metric="score"))
    row = dict(name="one", run_root=str(host), status="running")
    assert core._overview_config(root, row, {}, {})["primary_metric"] == "score"
    core._overview_config(root, dict(row, status="completed"), {}, {})
    assert len(calls) == 1
    recipe.write_text("updated config")
    core._overview_config(root, row, {}, {})
    assert len(calls) == 2


def test_overview_build_uses_light_state_without_copying_or_full_detail(lab, monkeypatch):
    _, core, root = lab
    run = RecordBuilder(root / "local_runs/one/run")
    run.fact("evaluation_recorded", evaluation_id="baseline", purpose="val", metrics=dict(score=42), metadata=dict(complete=True))
    monkeypatch.setattr(core, "discover_runs", lambda *a, **k: [dict(name="one", run_root=str(run.directory.parent), run_dir=str(run.directory), status="completed")])
    monkeypatch.setattr(core, "_overview_config", lambda *a: dict(primary_metric="score"))
    def forbidden(*a, **k):
        pytest.fail("Overview must use light event summaries, not full detail or container copies")
    monkeypatch.setattr(core, "_read_archive", forbidden)
    monkeypatch.setattr(core, "sync_container_run", forbidden)
    value = core._build_overview(root, 5)
    assert value["counts"] == dict(completed=1)
    assert value["board"][0]["score"] == 42



def test_agent_native_usage_deduplicates_sessions_and_includes_separate_framework_calls(lab):
    _, core, root = lab
    run = RecordBuilder(root / "run")
    run.fact("usage_recorded", artifacts=[run.reference(dict(context=dict(run_id="experiment"),
        call_id="framework-call", call_count=1, metering="provider", usage=dict(known_tokens=7,complete=True)))])
    value = dict(native_session_id="session-A", sequence=0, call_id="agent-call", source="agentic_session_sqlite",
        input_tokens=100,output_tokens=20,total_tokens=120,calls=2,complete=True)
    reference = run.reference(value, "executions/a/artifacts/native-usage.json")
    for _ in range(2):
        run.fact("runtime_recorded", metadata=dict(execution_id="a"), artifacts=[reference])
    usage = core._read_archive(run.directory)["usage"]
    assert usage["native"]["total_tokens"] == 120
    assert usage["native"]["sessions"] == 1
    assert usage["reported_tokens"] == 127
    assert usage["reported_source"] == "framework_and_native_agent_sessions"
    assert core._quick_run_state(run.directory)["usage"] == usage


def test_opro_preset_attempts_match_preview_and_saved_configuration(scope_project):
    import yaml

    api, _, root = scope_project
    base = "searchqa/scope-fixture.yaml"
    scope = _scope_call(api, root, base, "opro")
    assert scope["success"], scope
    expected = scope["selection"]["loop"]["max_attempts"]
    assert expected == 4
    for action, override in (("preview-yaml", {}), ("save", {}), ("save", {"max_attempts": 2})):
        result = _scope_call(
            api, root, base, "opro", action,
            name=f"opro-{action}-{override.get('max_attempts', 'default')}",
            **override,
        )
        assert result["success"], result
        document = yaml.safe_load(result["content"])
        assert document["loop"]["max_attempts"] == override.get("max_attempts", expected)
        assert document["orchestrator"]["config"]["candidate_count"] == 4


def test_checkpoint_api_shares_cli_selection_and_runs_branch(lab, recipe_config, monkeypatch):
    from corsi.kernel.assembly import create_run
    from corsi.kernel.recipe import normalize_recipe
    from tests.integration.cli.test_cli import checked

    api, core, root = lab
    for part in ("src/corsi", "library", "tests"):
        target = root / part
        if target.is_dir():
            target.rmdir()
        target.symlink_to(PROJECT / part, target_is_directory=True)
    source = root / "local_runs/source"
    recipe_config["loop"]["max_attempts"] = 1
    recipe = normalize_recipe(recipe_config, base_dir=root)
    with create_run(recipe, run_dir=source) as run:
        run.run()

    def request(action, **fields):
        result = api.dispatch(
            "POST", "/api/checkpoints", dict(root=str(root), name="source", action=action, **fields)
        )
        assert result.pop("success"), result
        return result

    listing = request("list")
    assert listing == checked("checkpoint", "list", "--source", source)
    point, = listing["checkpoints"]
    selection = {key: point[key] for key in ("source_run_id", "checkpoint_id")}
    overrides = {"loop": {"max_attempts": 2}}
    override_file = root / "override.json"
    override_file.write_text(json.dumps(overrides))
    preview = request("preview", selection=selection, overrides=overrides)
    assert preview == checked(
        "checkpoint", "preview", "--source", source,
        "--source-run-id", point["source_run_id"], "--checkpoint-id", point["checkpoint_id"],
        "--override", override_file,
    )
    assert preview["start_round"] == 2
    created = request("create", selection=selection, overrides=overrides, branch_name="derived")
    assert created["branched_from"] == selection
    assert created["run_id"] != point["source_run_id"]
    destination = root / "local_runs/derived"
    source.rename(root / "moved-source")
    descriptor = core.describe_run(root, "derived")
    assert descriptor["resume_available"]
    launch = core._launch_pipeline

    def check_launch(root, name, commands, env):
        command, = commands
        assert command["argv"][:3] == [core._framework_python(root), "-m", "corsi"]
        assert env["PYTHONPATH"].split(os.pathsep) == [str(root / "src"), str(root)]
        launch(root, name, commands, env=env)

    monkeypatch.setattr(core, "_launch_pipeline", check_launch)
    response = api.dispatch(
        "POST", "/api/resume", dict(root=str(root), name="derived", dry_run=False, confirm=True)
    )
    assert response["success"], response
    core._PIPELINES["derived"].join(40)
    assert not core._PIPELINES["derived"].is_alive()
    details = core.describe_run(root, "derived")
    assert details["result"]["run_id"] == created["run_id"], details
    assert details["status"] == "completed"
    assert (destination / "run.lock").is_file()
    events = [json.loads(line)["event"] for line in (destination / "archive.jsonl").read_text().splitlines()]
    assert [event["attempt_id"] for event in events if event["kind"] == "attempt_started"] == ["attempt-1"]
    assert any(
        event["kind"] == "call_result" and event["attempt_id"] == "attempt-1"
        and event["status"] == "completed"
        for event in events
    )


def test_tree_branch_summary_connects_new_attempt_to_inherited_parent(lab):
    _, core, root = lab
    run = RecordBuilder(root / "run")
    run.fact("snapshot_recorded", snapshot={"snapshot_id": "root-snapshot"})
    nodes = [
        dict(node_id="root", snapshot_id="root-snapshot", parent_node_id=None,
             status="root", evaluations=[]),
        dict(node_id="attempt-0-branch-0", snapshot_id="parent", parent_node_id="root",
             parent_snapshot_id="root-snapshot", status="admitted", evolution_round="round-0",
             evaluations=[dict(evaluation_id="candidate", snapshot_id="parent", purpose="val",
                               complete=True, metrics={"score": 2})]),
    ]
    reference = run.reference(nodes, "checkpoints/imported-candidates.json")
    run.fact("checkpoint_imported", metadata=dict(method="tree_exploration", current_version="parent"),
             artifacts=[reference])
    run.fact("attempt_started", attempt_id="attempt-1-branch-0",
             metadata={"evolution_round": "round-1"}, parent={"snapshot_id": "parent"})
    summary = core._read_archive(run.directory)
    tree = summary["evolution_tree"]
    assert tree["selected_version"] == "parent"
    root_node, inherited, next_node = tree["nodes"]
    assert root_node["node_id"] == inherited["parent_node_id"]
    assert inherited["committed"] and inherited["evaluations"][0]["split"] == "val"
    assert next_node["parent_node_id"] == inherited["node_id"]

    import io
    import tarfile

    done = subprocess.run(
        [sys.executable, "-c", core._summary_copy_program(), str(run.directory)],
        capture_output=True, check=True,
    )
    with tarfile.open(fileobj=io.BytesIO(done.stdout)) as archive:
        assert reference["path"] in archive.getnames()
