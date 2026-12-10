# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Unit tests for V1 WorkspaceManager: leases, pre-release archive, orphan reconciliation, low-copy, and stat scan."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from corsi.contracts.models import FileChange, FileState, ScopeSpec
from corsi.substrate.storage import workspace_manager
from corsi.substrate.storage.scope_guard import ScopeGuard
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot

pytestmark = pytest.mark.unit


def _make_store_and_parent(tmp_path: Path):
    store = SnapshotStore(tmp_path / "run", FileRules(lambda _: True, "all"), run_id="run-1")
    parent = store.save(
        build_snapshot(
            {
                "src/a.py": FileState(b"print('a')\n"),
                "src/b.py": FileState(b"print('b')\n"),
                "docs/ref.txt": FileState(b"readonly-doc\n"),
                "docs/tool.sh": FileState(b"#!/bin/sh\necho hi\n", executable=True),
                "secret/test.py": FileState(b"assert True\n"),
            }
        )
    )
    scope = ScopeGuard(
        ScopeSpec(
            editable_globs=("src/**",),
            readonly_globs=("docs/**",),
            no_access_globs=("secret/**",),
        )
    )
    return store, parent, scope


def test_graded_low_copy_never_hardlinks_editable_and_locks_readonly(tmp_path: Path) -> None:
    store, parent, scope = _make_store_and_parent(tmp_path)
    managed = store.provision_workspace(parent, scope, execution_id="exec-1")
    try:
        editable_file = managed.path / "src/a.py"
        ro_nonexec = managed.path / "docs/ref.txt"
        ro_exec = managed.path / "docs/tool.sh"

        # Editable file must ALWAYS have st_nlink == 1 (never hardlinked to CAS).
        assert editable_file.lstat().st_nlink == 1
        assert editable_file.lstat().st_mode & 0o200
        # Read-only files must have zero write bits.
        assert (ro_nonexec.lstat().st_mode & 0o222) == 0
        assert (ro_exec.lstat().st_mode & 0o222) == 0
        assert ro_exec.lstat().st_mode & 0o111
        # StatIndex persisted outside workspace directory.
        assert managed.stat_index_path.is_file()
        assert not managed.stat_index_path.is_relative_to(managed.path)
        assert not (managed.path / "secret/test.py").exists()

        # Modifying editable copy must NEVER affect CAS object.
        editable_file.write_bytes(b"modified-a")
        cas_sha = hashlib.sha256(b"print('a')\n").hexdigest()
        assert store.cas.read_bytes(cas_sha) == b"print('a')\n"
    finally:
        store.release_workspace(managed.lease.lease_id)

    lease = store.workspaces.get_lease(managed.lease.lease_id)
    assert lease is not None and lease.state == "released"
    assert not managed.path.exists()
    assert not managed.stat_index_path.exists()


def test_incremental_scan_skips_unchanged_and_catches_racy_clean_same_size(tmp_path: Path, monkeypatch) -> None:
    store, parent, scope = _make_store_and_parent(tmp_path)
    managed = store.provision_workspace(parent, scope, execution_id="exec-racy")
    try:
        # 1. Advance StatIndex saved_at_ns past the subsecond racy window so unchanged files skip hashing.
        idx = store.workspaces.load_stat_index(managed.lease.lease_id)
        assert idx is not None
        workspace_manager.StatIndex(idx.lease_id, idx.saved_at_ns + 10_000_000_000, idx.entries).save(
            managed.stat_index_path
        )

        read_calls: list[str] = []
        orig_read = workspace_manager.read_regular_file

        def tracked_read(root: Path, relative: str, *, error_cls=ValueError):
            read_calls.append(relative)
            return orig_read(root, relative, error_cls=error_cls)

        monkeypatch.setattr(workspace_manager, "read_regular_file", tracked_read)

        # Modify only src/a.py; src/b.py, docs/ref.txt, docs/tool.sh must NOT be read!
        (managed.path / "src/a.py").write_bytes(b"print('changed')\n")
        from corsi.substrate.storage.snapshot_store import CandidateDirectory

        cand = store.create_candidate(
            parent,
            CandidateDirectory(managed.path, parent.snapshot_id, scope, lease_id=managed.lease.lease_id),
        )
        assert cand.diff == (FileChange("src/a.py", "modified"),)
        assert read_calls == ["src/a.py"]

        # 2. Simulate racy-clean: fresh workspace inside racy window, same-size overwrite of src/b.py.
        managed2 = store.provision_workspace(parent, scope, execution_id="exec-racy-2")
        try:
            target_b = managed2.path / "src/b.py"
            orig_bytes = target_b.read_bytes()
            replacement = b"X" * len(orig_bytes)
            target_b.write_bytes(replacement)
            # Even if mtime were unchanged inside coarse window, racy check catches same-size rewrite.
            idx2 = store.workspaces.load_stat_index(managed2.lease.lease_id)
            assert idx2 is not None
            entry_b = idx2.entries["src/b.py"]
            info_b = target_b.lstat()
            racy_entry = type(entry_b)(
                path=entry_b.path,
                sha256=entry_b.sha256,
                size=info_b.st_size,
                mtime_ns=info_b.st_mtime_ns,
                ctime_ns=info_b.st_ctime_ns,
                ino=info_b.st_ino,
                dev=info_b.st_dev,
                executable=entry_b.executable,
                access=entry_b.access,
                materialized_at_ns=info_b.st_mtime_ns,
            )
            new_entries = dict(idx2.entries)
            new_entries["src/b.py"] = racy_entry
            workspace_manager.StatIndex(idx2.lease_id, info_b.st_mtime_ns, new_entries).save(managed2.stat_index_path)

            res2 = store.create_candidate(
                parent,
                CandidateDirectory(managed2.path, parent.snapshot_id, scope, lease_id=managed2.lease.lease_id),
            )
            assert res2.diff == (FileChange("src/b.py", "modified"),)
            assert res2.snapshot is not None
            assert res2.snapshot.files["src/b.py"].content == replacement
        finally:
            store.release_workspace(managed2.lease.lease_id)
    finally:
        store.release_workspace(managed.lease.lease_id)


def test_release_archives_before_delete_and_preserves_directory_on_archive_error(tmp_path: Path) -> None:
    store, parent, scope = _make_store_and_parent(tmp_path)
    managed = store.provision_workspace(parent, scope, execution_id="exec-archive")
    (managed.path / "diag.log").write_text("important-diagnostic", encoding="utf-8")

    def failing_archive(ws_dir: Path, lease) -> None:
        raise OSError("disk full during archive")

    with pytest.raises(OSError, match="disk full"):
        store.release_workspace(managed.lease.lease_id, archive_callback=failing_archive)

    # Directory and log MUST remain intact in 'releasing' state when archiving fails.
    assert (managed.path / "diag.log").read_text(encoding="utf-8") == "important-diagnostic"
    lease = store.workspaces.get_lease(managed.lease.lease_id)
    assert lease is not None and lease.state == "releasing"

    archived: list[str] = []

    def ok_archive(ws_dir: Path, lease) -> None:
        archived.append((ws_dir / "diag.log").read_text(encoding="utf-8"))

    final = store.release_workspace(managed.lease.lease_id, archive_callback=ok_archive)
    assert final.state == "released"
    assert archived == ["important-diagnostic"]
    assert not managed.path.exists()


def test_reconcile_orphans_cleans_dead_and_unregistered_while_preserving_active(tmp_path: Path) -> None:
    store, parent, scope = _make_store_and_parent(tmp_path)
    ws_root = store.run_root / "workspaces"

    active_ws = store.provision_workspace(parent, scope, workspace_parent=ws_root, execution_id="exec-live")
    dead_ws = store.provision_workspace(parent, scope, workspace_parent=ws_root, execution_id="exec-dead")
    (dead_ws.path / "orphan.log").write_text("crash-output", encoding="utf-8")
    unregistered = ws_root / "unregistered-ghost"
    unregistered.mkdir(parents=True)
    (unregistered / "ghost.txt").write_text("ghost", encoding="utf-8")

    archived_ids: list[str] = []

    def collect(ws_dir: Path, lease) -> None:
        archived_ids.append(lease.lease_id)

    report = store.reconcile_orphans(
        workspace_parent=ws_root,
        active_execution_ids={"exec-live"},
        archive_callback=collect,
    )

    assert active_ws.lease.lease_id in report["kept_active"]
    assert dead_ws.lease.lease_id in report["archived_and_removed"]
    assert "unregistered-ghost" in report["removed_unregistered"]
    assert active_ws.path.is_dir()
    assert not dead_ws.path.exists()
    assert not unregistered.exists()
    assert set(archived_ids) == {dead_ws.lease.lease_id, "unregistered-ghost"}
    assert store.workspaces.get_lease(dead_ws.lease.lease_id).state == "abandoned"
    assert store.workspaces.get_lease(active_ws.lease.lease_id).state == "active"
    assert os.path.isdir(active_ws.path)


def test_non_cow_readonly_isolated_by_default_and_hardlink_opt_in(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from corsi.substrate.storage.snapshot_store import ScopeViolation

    monkeypatch.setattr("corsi.substrate.storage.workspace_manager.try_reflink", lambda *_: False)
    store, parent, scope = _make_store_and_parent(tmp_path)
    ro_sha = parent_sha = None
    for rel, state in parent.files.items():
        if rel == "docs/ref.txt":
            ro_sha = hashlib.sha256(state.content).hexdigest()
            parent_sha = parent.snapshot_id
            break
    assert ro_sha is not None and parent_sha is not None

    # Default same-UID editable workspace copies READONLY instead of hardlinking on non-CoW filesystems.
    with store.edit(parent, scope) as workspace:
        ref = workspace.path / "docs/ref.txt"
        assert ref.lstat().st_nlink == 1
        ref.chmod(0o644)
        ref.write_bytes(b"tampered-on-ext4")
        with pytest.raises(ScopeViolation) as exc:
            store.create_candidate(parent, workspace)
        assert exc.value.paths == ("docs/ref.txt",)
    assert store.load(parent_sha) == parent

    # Explicit opt-in hardlinks non-executable READONLY files; release preserves CAS 0o444 mode.
    managed = store.provision_workspace(
        parent,
        scope,
        execution_id="exec-ro-link",
        allow_readonly_hardlink=True,
    )
    try:
        ref = managed.path / "docs/ref.txt"
        assert ref.lstat().st_nlink >= 2
        assert (ref.lstat().st_mode & 0o222) == 0
    finally:
        store.release_workspace(managed.lease.lease_id)

    cas_obj = store.cas.object_path(ro_sha)
    assert (cas_obj.lstat().st_mode & 0o222) == 0
