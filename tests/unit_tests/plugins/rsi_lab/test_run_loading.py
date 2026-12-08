# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Loading regressions ported from agent_evolving with shared service coverage."""

import json
from types import SimpleNamespace

import pytest

from tests.unit_tests.plugins.rsi_lab import test_rsi_lab as lab_fixtures
from tests.unit_tests.plugins.rsi_lab.test_rsi_lab import RecordBuilder

lab = lab_fixtures.lab


def mark_archive_copy(run, status):
    stat = (run.directory / "archive.jsonl").stat()
    (run.directory / ".rsi-lab-archive-copy.json").write_text(
        json.dumps(
            dict(
                kind="archive-copy",
                status=status,
                archive_signature=[stat.st_size, stat.st_mtime_ns],
            )
        ),
        encoding="utf-8",
    )


def test_light_list_does_not_treat_old_logs_or_job_flags_as_live(lab):
    _, core, root = lab
    run = RecordBuilder(root / "local_runs/old/run")
    run.fact("run_started")
    log = run.directory / "logs/runtime.log"
    log.parent.mkdir()
    log.write_text(json.dumps(dict(event="run_entered", time="2026-12-01T00:00:00Z")))
    core.lab_state_dir(root).mkdir(parents=True, exist_ok=True)
    (core.lab_state_dir(root) / "jobs.json").write_text(json.dumps(dict(jobs=dict(old=dict(status="running")))))
    (row,) = core.discover_runs(root, overview_only=True)
    assert row["status"] == "unknown" and row["live"] is False


@pytest.mark.parametrize("status", ["archived", "completed", "stopped"])
def test_imported_snapshot_labels_agree_and_expire_when_archive_changes(lab, status):
    _, core, root = lab
    run = RecordBuilder(root / "local_runs/imports/old")
    run.fact("run_started")
    if status == "completed":
        run.runtime("run:finished", dict(reason="attempt_limit"))
    mark_archive_copy(run, status)
    for light in (True, False):
        (row,) = core.discover_runs(root, overview_only=light)
        assert row["status"] == status and row["live"] is False
        assert row["execution"]["source"] == "archive_copy"
    assert core.describe_run(root, "imports/old")["status"] == status
    assert not core._terminal_display_path(root, "imports/old").exists()
    run.fact("attempt_started", attempt_id="new-attempt")
    assert core._archive_copy_execution(run.directory) is None
    assert core.discover_runs(root, overview_only=True)[0]["status"] == "unknown"


def test_live_process_overrides_an_imported_snapshot_label(lab, monkeypatch):
    _, core, root = lab
    run = RecordBuilder(root / "local_runs/imports/old")
    run.fact("run_started")
    mark_archive_copy(run, "archived")
    monkeypatch.setitem(core._PROCESSES, "imports/old", SimpleNamespace(poll=lambda: None))
    for light in (True, False):
        (row,) = core.discover_runs(root, overview_only=light)
        assert row["status"] == "running" and row["live"] is True
    assert core.describe_run(root, "imports/old")["execution"]["source"] == "process"


@pytest.mark.parametrize(
    "metadata", [[], {"kind": "archive-copy", "status": "running"}, {"kind": "other", "status": "completed"}]
)
def test_invalid_copy_metadata_is_not_execution_evidence(lab, metadata):
    _, core, root = lab
    run = RecordBuilder(root / "local_runs/imports/old")
    run.fact("run_started")
    (run.directory / ".rsi-lab-archive-copy.json").write_text(json.dumps(metadata))
    assert core._archive_copy_execution(run.directory) is None


def test_list_does_not_copy_new_unmanaged_stopped_containers(lab, monkeypatch):
    _, core, root = lab
    monkeypatch.setattr(
        core,
        "_merge_container_rows",
        lambda *args: [
            dict(
                name="outside",
                run_root=str(root / "outside"),
                run_dir=None,
                container="outside",
                _container_descriptor=dict(container="outside", run_name="outside"),
            )
        ],
    )
    monkeypatch.setattr(core, "execution_state", lambda *args, **kwargs: dict(status="exited", source="container"))

    def forbidden(*args, **kwargs):
        pytest.fail("A list must not copy all unrelated historical containers")

    monkeypatch.setattr(core, "_sync_exited_archive", forbidden)
    (row,) = core.discover_runs(root)
    assert row["status"] == "unknown"
    assert row["run_dir"] is None


def test_checkout_adapter_runtime_setting_survives_shared_move(lab, monkeypatch):
    _, core, root = lab
    runtime = root / "runtime"
    for part in ("src/corsi", "examples", "library"):
        (runtime / part).mkdir(parents=True)
    config = root / "plugins/rsi-lab/config.yaml"
    config.parent.mkdir(parents=True)
    config.write_text("artifact_runtime_root: " + runtime.as_posix(), encoding="utf-8")
    monkeypatch.setattr(core, "__file__", str(root / "apps/rsi_lab/tools/rsi_lab_core.py"))
    roots, warnings = core._artifact_runtime_roots(root)
    assert roots == [root, runtime] and warnings == []


def test_upstream_summary_cache_is_rebuilt_for_current_score_projection(lab, monkeypatch):
    _, core, root = lab
    run = RecordBuilder(root / "run")
    run.fact("run_started")
    calls = []

    def read(directory):
        calls.append(directory)
        return dict(run_id="experiment", selected_version="retained", usage={})

    monkeypatch.setattr(core, "_quick_run_state", read)
    core._list_run_state(root, run.directory)
    (path,) = (core.lab_state_dir(root) / "run-summaries").glob("*.json")
    saved = json.loads(path.read_text(encoding="utf-8"))
    saved.update(version=1, summary=dict(run_id="experiment", selected_version="old-projection"))
    path.write_text(json.dumps(saved), encoding="utf-8")
    assert core._list_run_state(root, run.directory)["selected_version"] == "retained"
    assert len(calls) == 2


def test_light_run_api_returns_records_before_summaries(lab, monkeypatch):
    api, core, root = lab
    run = RecordBuilder(root / "local_runs/one/run")
    run.fact("run_started")

    def forbidden(*args, **kwargs):
        pytest.fail("Initial records response must not read scores, usage or historical containers")

    for name in ("_quick_run_state", "_inspect_listing", "execution_state"):
        monkeypatch.setattr(core, name, forbidden)
    result = api.dispatch("GET", "/api/runs", dict(root=str(root), light="1"))
    assert result["success"] and result["summary_pending"]
    assert [row["name"] for row in result["runs"]] == ["one"]


def test_list_summary_persists_and_rebuilds_only_for_changed_inputs(lab, monkeypatch):
    _, core, root = lab
    run = RecordBuilder(root / "run")
    run.runtime("run:finished", dict(reason="attempt_limit"))
    original = core._quick_run_state
    calls = []

    def read(directory):
        calls.append(directory)
        return original(directory)

    monkeypatch.setattr(core, "_quick_run_state", read)
    first = core._list_run_state(root, run.directory)
    assert first["result"]["reason"] == "attempt_limit"
    # No process-local cache is needed: the JSON file is sufficient.
    assert core._list_run_state(root, run.directory) == first
    assert len(calls) == 1
    supplement = run.directory / "logs/native-usage.json"
    supplement.parent.mkdir(exist_ok=True)
    supplement.write_text("{}")
    core._list_run_state(root, run.directory)
    assert len(calls) == 2
    run.fact("attempt_started", attempt_id="new")
    core._list_run_state(root, run.directory)
    assert len(calls) == 3
    core._write_json(run.directory.parent / core.MIRROR_META_NAME, dict(refreshed_at="new"))
    core._list_run_state(root, run.directory)
    assert len(calls) == 4


def test_list_summary_does_not_persist_failed_projection(lab, monkeypatch):
    _, core, root = lab
    run = RecordBuilder(root / "run")
    run.fact("run_started")
    replies = iter(
        [
            dict(run_id="experiment", error="missing final artifact"),
            dict(run_id="experiment", result={"reason": "attempt_limit"}, usage={}),
        ]
    )
    monkeypatch.setattr(core, "_quick_run_state", lambda directory: next(replies))
    assert core._list_run_state(root, run.directory)["error"]
    assert core._list_run_state(root, run.directory)["result"]
    assert core._list_run_state(root, run.directory)["result"]


def test_stopped_list_summary_reuses_error_until_archive_changes(lab, monkeypatch):
    _, core, root = lab
    run = RecordBuilder(root / "run")
    run.fact("run_started")
    calls = []

    def read(directory):
        calls.append(1)
        return dict(run_id="experiment", error="missing archived result", usage={})

    monkeypatch.setattr(core, "_quick_run_state", read)
    first = core._list_run_state(root, run.directory, cache_errors=True)
    assert core._list_run_state(root, run.directory) == first
    assert len(calls) == 1
    run.fact("attempt_started", attempt_id="resumed")
    core._list_run_state(root, run.directory)
    assert len(calls) == 2


def test_overview_discovery_skips_history_inspection_and_summary_loading(lab, monkeypatch):
    _, core, root = lab
    for index in range(12):
        run = RecordBuilder(root / f"local_runs/old-{index}/run")
        run.fact("run_started")

    def forbidden(*args, **kwargs):
        pytest.fail("Overview discovery must not verify historical containers or read summaries")

    monkeypatch.setattr(core, "_inspect_listing", forbidden)
    monkeypatch.setattr(core, "_list_run_state", forbidden)
    monkeypatch.setattr(core, "execution_state", forbidden)
    rows = core.discover_runs(root, limit=5, include_stopped_containers=False, overview_only=True)
    assert len(rows) == 5


def test_overview_adopted_run_uses_existing_live_listing(lab, monkeypatch):
    _, core, root = lab
    monkeypatch.setattr(
        core,
        "_adopted_containers",
        lambda root: [dict(run_name="adopted", container="full-id", container_name="corsi-live", running=False)],
    )
    monkeypatch.setattr(
        core,
        "list_containers",
        lambda **kwargs: [dict(run_name="live", container="corsi-live", running=True, state="running")],
    )
    monkeypatch.setattr(core, "_mirror_descriptors", lambda root: [])
    monkeypatch.setattr(core, "_volume_descriptors", lambda *args: [])
    rows = core._merge_container_rows(root, [], include_stopped=False)
    assert len(rows) == 1
    assert rows[0]["name"] == "adopted" and rows[0]["live"] is True


def test_overview_loads_only_visible_summaries(lab, monkeypatch):
    _, core, root = lab
    rows = [
        dict(name=f"old-{i}", run_root=str(root / f"old-{i}"), run_dir=str(root / f"old-{i}/run"), status="completed")
        for i in range(12)
    ]

    def discover(*args, **kwargs):
        assert kwargs["overview_only"] is True
        return rows

    monkeypatch.setattr(core, "discover_runs", discover)
    loaded = []

    def state(platform, directory, **kwargs):
        loaded.append(directory)
        return dict(attempts=1, evaluations=[], usage={})

    monkeypatch.setattr(core, "_list_run_state", state)
    monkeypatch.setattr(core, "_overview_config", lambda *args: dict(primary_metric="score"))
    value = core._build_overview(root, 5)
    assert len(loaded) == len(value["board"]) == 5
    assert value["total"] == 12
