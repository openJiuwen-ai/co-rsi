# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Core archive-copy and snapshot loading invariants for RSI Lab."""

import json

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


@pytest.mark.parametrize("status", ["archived", "completed"])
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


@pytest.mark.parametrize("metadata", [[], {"kind": "archive-copy", "status": "running"}])
def test_invalid_copy_metadata_is_not_execution_evidence(lab, metadata):
    _, core, root = lab
    run = RecordBuilder(root / "local_runs/imports/old")
    run.fact("run_started")
    (run.directory / ".rsi-lab-archive-copy.json").write_text(json.dumps(metadata))
    assert core._archive_copy_execution(run.directory) is None
