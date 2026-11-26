# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Native read views retain public validation and live-prefix semantics."""

import json
from collections import Counter

import pytest

from corsi.contracts.models import FileState
from corsi.kernel.state.journal import Journal
from corsi.reports import reading_view as view
from corsi.substrate.reporting import read_report as public_report
from corsi.substrate.storage.archive import Archive, ArchiveError
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot
from tests.support.paths import PROJECT


@pytest.fixture
def recorded(tmp_path):
    root = tmp_path / "run"
    store = SnapshotStore(root, FileRules(lambda _: True, "all"))
    snapshot = store.save(build_snapshot({"solver.py": FileState(b"pass\n")}))
    ledger = Archive(root, "run", snapshots={"run": store})
    journal = Journal(ledger)
    journal.put(
        "recipe:identity",
        dict(config=dict(loop=dict(budget=dict(currency="USD", cost_basis="estimate")))),
    )
    ledger.append(
        dict(
            kind="snapshot_recorded",
            run_id="run",
            record_id="root",
            occurred_at="2026-11-19T15:00:00+08:00",
            snapshot=dict(run_id="run", snapshot_id=snapshot.snapshot_id),
        )
    )
    (root / "preparation").mkdir()
    prices = PROJECT / "config/model_prices.example.yaml"
    (root / "preparation/prices.yaml").write_bytes(prices.read_bytes())
    return root, ledger, journal


def test_read_matches_public_reader_reuses_copy_and_cleans_up(recorded, monkeypatch):
    root, ledger, _ = recorded
    before = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    expected = public_report(root)
    counts = Counter()
    original = view._Source.read

    def counted(self, relative):
        counts[relative] += 1
        return original(self, relative)

    monkeypatch.setattr(view._Source, "read", counted)
    with view.reading_scope():
        native = view.reading_directory(root)
        assert native != root and native.is_dir()
        first = view.read_report(root)
        assert first == expected
        first["usage"]["known_tokens"] = 999
        assert view.read_report(root) == expected
        assert view.reading_directory(root, sequence=expected["sequence"]) == native
        assert max(count for path, count in counts.items() if path.startswith("runtime/")) == 1
    assert not native.exists()
    assert before == {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_new_operation_rejects_tampering(recorded):
    root, ledger, _ = recorded
    assert view.read_report(root) == public_report(root)
    artifact = ledger.history()[0]["event"]["artifacts"][0]["path"]
    (root / artifact).write_text('{"tampered":true}')
    with pytest.raises(ArchiveError):
        view.read_report(root)


def test_one_operation_keeps_one_prefix_and_next_sees_append(recorded):
    root, _, journal = recorded
    with view.reading_scope():
        first = view.read_report(root)
        journal.put("after", dict(value=1))
        assert view.read_report(root) == first
        with pytest.raises(ValueError, match="mix committed prefixes"):
            view.reading_directory(root, sequence=first["sequence"] + 1)
    assert view.read_report(root)["sequence"] == first["sequence"] + 1


@pytest.mark.parametrize("kind", ["symlink", "escape"])
def test_unsafe_artifact_paths_are_not_followed(recorded, tmp_path, kind):
    root, ledger, _ = recorded
    artifact = ledger.history()[0]["event"]["artifacts"][0]["path"]
    outside = tmp_path / "private.json"
    outside.write_text("private")
    if kind == "symlink":
        (root / artifact).unlink()
        (root / artifact).symlink_to(outside)
    else:
        lines = (root / "archive.jsonl").read_text().splitlines()
        event = json.loads(lines[0])
        event["event"]["artifacts"][0]["path"] = "../private.json"
        lines[0] = json.dumps(event)
        (root / "archive.jsonl").write_text("\n".join(lines) + "\n")
    with pytest.raises((OSError, ValueError, ArchiveError)):
        view.read_report(root)


def test_partial_tail_stays_incomplete(recorded):
    root, _, _ = recorded
    with (root / "archive.jsonl").open("ab") as stream:
        stream.write(b'{"unfinished":')
    assert view.read_report(root) == public_report(root)
    assert view.read_report(root)["complete_read"] is False


def test_descriptor_cache_is_bounded_without_losing_artifacts(recorded):
    root, _, journal = recorded
    for index in range(140):
        ref = journal.archive.write_json_artifact(f"group-{index}/value.json", dict(value=index))
        journal.archive.append(
            dict(
                kind="runtime_recorded",
                run_id="run",
                record_id=f"item-{index}",
                occurred_at="2026-11-19T15:00:00+08:00",
                metadata=dict(key=f"item-{index}"),
                artifacts=[ref],
            )
        )
    assert view.read_report(root) == public_report(root)
