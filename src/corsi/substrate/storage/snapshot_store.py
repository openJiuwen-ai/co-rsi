# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Complete, content-addressed snapshots and candidate assembly (S_02).

Managed-file selection is supplied by the substrate; ScopeGuard resolves file
permissions. This module does not define glob syntax or perform version promotion.
Capture and candidate scans require a quiescent source directory.
"""

from __future__ import annotations

import base64
import binascii
import difflib
import hashlib
import json
import os
import re
import stat
import tempfile
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType

from corsi.contracts.models import (
    FileAccess,
    FileChange,
    FileState,
    ScopeView,
    Snapshot,
    validate_relative_path,
)
from corsi.substrate.storage.scope_guard import ScopeGuard, ScopeViolationDetail


class SnapshotError(RuntimeError):
    """A snapshot operation failed without delivering a usable result."""


class ScopeViolation(SnapshotError):
    def __init__(
        self,
        paths: Iterable[str],
        *,
        violations: tuple[ScopeViolationDetail, ...] = (),
        unmanaged_paths: tuple[str, ...] = (),
    ) -> None:
        self.paths = tuple(sorted(set(paths)))
        self.violations = violations
        self.unmanaged_paths = unmanaged_paths
        reasons = []
        for item in violations:
            matches = ", ".join(f"{rule.access}: {rule.pattern}" for rule in item.matched_rules)
            reasons.append(
                f"{item.path} ({item.kind}, {item.access}; {matches or 'unauthorized: no matching rule'})"
            )
        reasons.extend(f"{path} (outside managed scope)" for path in unmanaged_paths)
        detail = "; ".join(reasons) if reasons else ", ".join(self.paths)
        super().__init__(f"Candidate contains unauthorized changes: {detail}")


@dataclass(frozen=True)
class FileRules:
    """Run-fixed file selection policy; callbacks are trusted substrate code.

    `managed` decides whether a newly created file belongs to the target.
    `exclude` supplements mandatory Python cache filtering and is also applied
    to ancestor directory paths. `description` identifies the selection in errors.
    """

    managed: Callable[[str], bool]
    description: str
    exclude: Callable[[str], bool] | None = None

    def excludes(self, path: str, *, directory: bool = False) -> bool:
        parts = path.split("/")
        directories = parts if directory else parts[:-1]
        if "__pycache__" in directories or (not directory and path.endswith(".pyc")):
            return True
        return self.exclude is not None and any(
            self.exclude("/".join(parts[:index])) for index in range(1, len(parts) + 1)
        )


@dataclass(frozen=True)
class CandidateResult:
    """A saved candidate or an explicit no-change result, never a promotion."""

    snapshot: Snapshot | None
    diff: tuple[FileChange, ...]

    @property
    def no_change(self) -> bool:
        return self.snapshot is None


def _canonical(data: dict) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def _file_records(files: Mapping[str, FileState]) -> dict:
    return {
        path: {
            "content": base64.b64encode(state.content).decode("ascii"),
            "executable": state.executable,
        }
        for path, state in files.items()
    }


def _identity(files: Mapping[str, FileState], parent_id: str | None, root_id: str | None) -> str:
    payload = {"files": _file_records(files), "parent_id": parent_id}
    if parent_id is not None:
        payload["root_id"] = root_id
    return hashlib.sha256(_canonical(payload)).hexdigest()


def _check_id(value: object) -> None:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise SnapshotError(f"Invalid snapshot identifier: {value!r}")


def _validate_snapshot(snapshot: Snapshot) -> None:
    _check_id(snapshot.snapshot_id)
    _check_id(snapshot.root_id)
    if snapshot.parent_id is None:
        if snapshot.root_id != snapshot.snapshot_id:
            raise SnapshotError("Root snapshot must reference itself as root_id")
    else:
        _check_id(snapshot.parent_id)
        if snapshot.snapshot_id in (snapshot.parent_id, snapshot.root_id):
            raise SnapshotError("Successor cannot be its own parent or root")
    for path in snapshot.files:
        for ancestor in Path(path).parents:
            if ancestor.as_posix() in snapshot.files:
                raise SnapshotError(f"File/directory path conflict: {path}")
    if _identity(snapshot.files, snapshot.parent_id, snapshot.root_id) != snapshot.snapshot_id:
        raise SnapshotError("Snapshot content or ancestry does not match its identifier")


def build_snapshot(files: Mapping[str, FileState], *, parent: Snapshot | None = None) -> Snapshot:
    """Construct a root or successor with canonical identity and owned file state."""
    files = dict(files)
    if parent is not None:
        _validate_snapshot(parent)
    parent_id = parent.snapshot_id if parent is not None else None
    root_id = parent.root_id if parent is not None else None
    snapshot_id = _identity(files, parent_id, root_id)
    snapshot = Snapshot(snapshot_id, parent_id, root_id or snapshot_id, files)
    _validate_snapshot(snapshot)
    return snapshot


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise SnapshotError(f"Duplicate JSON field: {key}")
        result[key] = value
    return result


def _decode_snapshot(raw: bytes) -> Snapshot:
    try:
        data = json.loads(raw, object_pairs_hook=_unique_object)
        if not isinstance(data, dict) or set(data) != {
            "snapshot_id",
            "parent_id",
            "root_id",
            "files",
        }:
            raise SnapshotError("Invalid snapshot record fields")
        if not isinstance(data["files"], dict):
            raise SnapshotError("Snapshot files must be a path-indexed object")
        files = {}
        for path, entry in data["files"].items():
            if not isinstance(entry, dict) or set(entry) != {"content", "executable"}:
                raise SnapshotError(f"Invalid file record: {path}")
            encoded = entry["content"]
            if not isinstance(encoded, str):
                raise SnapshotError(f"Invalid Base64 content: {path}")
            content = base64.b64decode(encoded, validate=True)
            if base64.b64encode(content).decode("ascii") != encoded:
                raise SnapshotError(f"Noncanonical Base64 content: {path}")
            files[path] = FileState(content, entry["executable"])
        snapshot = Snapshot(data["snapshot_id"], data["parent_id"], data["root_id"], files)
        _validate_snapshot(snapshot)
        return snapshot
    except (ValueError, TypeError, UnicodeError, binascii.Error) as exc:
        raise SnapshotError(f"Invalid snapshot data: {exc}") from exc


def _directory(path: Path) -> None:
    if not stat.S_ISDIR(path.lstat().st_mode):
        raise SnapshotError(f"Expected a directory without symlinks: {path}")


def _file_path(root: Path, relative: str, *, create_parents: bool = False) -> Path:
    validate_relative_path(relative)
    _directory(root)
    current = root
    for part in relative.split("/")[:-1]:
        current /= part
        if create_parents:
            try:
                current.mkdir()
            except FileExistsError:
                pass
        _directory(current)
    return root / relative


def _read_file(root: Path, relative: str) -> FileState:
    path = _file_path(root, relative)
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise SnapshotError(f"Expected a regular file without symlinks: {path}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        opened = os.fstat(stream.fileno())
        if not stat.S_ISREG(opened.st_mode) or (before.st_dev, before.st_ino) != (
            opened.st_dev,
            opened.st_ino,
        ):
            raise SnapshotError(f"File changed during capture: {path}")
        return FileState(stream.read(), bool(opened.st_mode & 0o111))


def _write_file(root: Path, relative: str, state: FileState, *, readonly: bool) -> None:
    path = _file_path(root, relative, create_parents=True)
    # Exclusive creation catches collisions on case-insensitive filesystems too.
    with path.open("xb") as stream:
        stream.write(state.content)
    mode = 0o555 if state.executable else 0o444
    path.chmod(mode if readonly else mode | 0o200)


def _scan(root: Path, rules: FileRules | None = None) -> dict[str, FileState]:
    _directory(root)
    files = {}

    def visit(directory: Path) -> None:
        with os.scandir(directory) as entries:
            for entry in entries:
                path = Path(entry.path)
                relative = path.relative_to(root).as_posix()
                is_directory = entry.is_dir(follow_symlinks=False)
                if rules is not None and rules.excludes(relative, directory=is_directory):
                    continue
                if is_directory:
                    _directory(path)
                    visit(path)
                else:
                    files[relative] = _read_file(root, relative)

    visit(root)
    return files


def actual_diff(
    before: Mapping[str, FileState], after: Mapping[str, FileState]
) -> tuple[FileChange, ...]:
    changes = []
    for path in sorted(before.keys() | after.keys()):
        if path not in before:
            changes.append(FileChange(path, "added"))
        elif path not in after:
            changes.append(FileChange(path, "deleted"))
        elif before[path] != after[path]:
            changes.append(FileChange(path, "modified"))
    return tuple(changes)


def format_diff(before: Mapping[str, FileState], after: Mapping[str, FileState]) -> str:
    """Human-readable display only; authorization always uses actual_diff."""
    sections = []
    for change in actual_diff(before, after):
        old, new = before.get(change.path), after.get(change.path)
        old_bytes, new_bytes = old.content if old else b"", new.content if new else b""
        sections.append(f"{change.kind}: {change.path}\n")
        if old is not None and new is not None and old.executable != new.executable:
            sections.append(f"executable: {old.executable} -> {new.executable}\n")
        try:
            old_text, new_text = old_bytes.decode("utf-8"), new_bytes.decode("utf-8")
        except UnicodeDecodeError:
            sections.append(f"binary: {len(old_bytes)} -> {len(new_bytes)} bytes\n")
            continue
        if "\x00" in old_text or "\x00" in new_text:
            sections.append(f"binary: {len(old_bytes)} -> {len(new_bytes)} bytes\n")
            continue
        for line in difflib.unified_diff(
            old_text.splitlines(keepends=True),
            new_text.splitlines(keepends=True),
            fromfile=f"a/{change.path}" if old else "/dev/null",
            tofile=f"b/{change.path}" if new else "/dev/null",
        ):
            sections.append(line)
            if not line.endswith("\n"):
                sections.append("\n\\ No newline at end of file\n")
    return "".join(sections)


def _visible(snapshot: Snapshot, scope: ScopeGuard, *, warn: bool = True) -> dict[str, FileState]:
    return {path: snapshot.files[path] for path in scope.visible_paths(snapshot.files, warn=warn)}


@dataclass(frozen=True)
class CandidateDirectory:
    """CandidateWorkspace capability backed by an independently materialized tree."""

    path: Path
    parent_id: str
    scope: ScopeGuard
    max_operations: int | None = None
    resource_validator: Callable[[bytes], object] | None = None
    _operations: int = field(default=0, init=False)

    def _reserve(self) -> None:
        if self.max_operations is not None:
            operations = self._operations + 1
            if operations > self.max_operations:
                raise ValueError("Component patch exceeds edit budget")
            object.__setattr__(self, "_operations", operations)

    def list_paths(self) -> tuple[str, ...]:
        return tuple(
            sorted(
                path
                for path in _scan(self.path)
                if self.scope.resolve(path) in (FileAccess.EDITABLE, FileAccess.READONLY)
            )
        )

    def access(self, path: str) -> str:
        validate_relative_path(path)
        return self.scope.resolve(path).value

    def read_bytes(self, path: str) -> bytes:
        validate_relative_path(path)
        if self.scope.resolve(path) not in (FileAccess.EDITABLE, FileAccess.READONLY):
            raise ScopeViolation((path,))
        return _read_file(self.path, path).content

    def write_bytes(self, path: str, content: bytes) -> None:
        validate_relative_path(path)
        kind = "modified" if (self.path / path).exists() else "added"
        self._check_change(FileChange(path, kind))
        if not isinstance(content, bytes):
            raise TypeError("Candidate file contents must be bytes")
        self._reserve()
        if path == "agent.yaml" and self.resource_validator is not None:
            self.resource_validator(content)
        destination = _file_path(self.path, path, create_parents=True)
        if destination.exists() or destination.is_symlink():
            _read_file(self.path, path)
        flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
        with os.fdopen(os.open(destination, flags, 0o644), "wb") as stream:
            stream.write(content)

    def delete(self, path: str) -> None:
        validate_relative_path(path)
        self._check_change(FileChange(path, "deleted"))
        self._reserve()
        if path == "agent.yaml" and self.resource_validator is not None:
            raise ValueError("Agent resource configuration cannot be deleted")
        _read_file(self.path, path)
        _file_path(self.path, path).unlink()

    def _check_change(self, change: FileChange) -> None:
        violations = self.scope.violations((change,))
        if violations:
            raise ScopeViolation((change.path,), violations=violations)


class SnapshotStore:
    def __init__(self, directory: Path, rules: FileRules, *, create: bool = True) -> None:
        self.directory = Path(directory) / "snapshots"
        if create:
            self.directory.mkdir(parents=True, exist_ok=True)
        _directory(self.directory)
        self._rules = rules

    def save(self, snapshot: Snapshot) -> Snapshot:
        _validate_snapshot(snapshot)
        destination = self.directory / f"{snapshot.snapshot_id}.json"
        record = {
            "snapshot_id": snapshot.snapshot_id,
            "parent_id": snapshot.parent_id,
            "root_id": snapshot.root_id,
            "files": _file_records(snapshot.files),
        }
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=self.directory, prefix=".snapshot-", delete=False
            ) as stream:
                temporary = Path(stream.name)
                stream.write(_canonical(record))
                stream.flush()
                os.fsync(stream.fileno())
            try:
                # A hard link atomically publishes the complete inode without replacement.
                os.link(temporary, destination)
            except FileExistsError:
                existing = self.load(snapshot.snapshot_id)
                if existing != snapshot:
                    raise SnapshotError(
                        f"Existing snapshot differs: {snapshot.snapshot_id}"
                    ) from None
            return snapshot
        except OSError as exc:
            raise SnapshotError(f"Cannot save snapshot {snapshot.snapshot_id}: {exc}") from exc
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def load(self, snapshot_id: str) -> Snapshot:
        _check_id(snapshot_id)
        try:
            snapshot = _decode_snapshot(_read_file(self.directory, f"{snapshot_id}.json").content)
        except OSError as exc:
            raise SnapshotError(f"Cannot load snapshot {snapshot_id}: {exc}") from exc
        if snapshot.snapshot_id != snapshot_id:
            raise SnapshotError(
                f"Stored snapshot identifier does not match filename: {snapshot_id}"
            )
        return snapshot

    @contextmanager
    def materialize_selected(self, snapshot_id, select, *, workspace_parent=None):
        """Validate the entire stored identity, decoding/materializing selected files only.

        Canonical records written by save are streamed one file at a time. Invalid,
        noncanonical or oversized records fail before exposing a workspace.
        """
        from corsi.substrate.storage.snapshot_projection import read_selected
        _check_id(snapshot_id)
        path = _file_path(self.directory, f"{snapshot_id}.json")
        before = path.lstat()
        if not stat.S_ISREG(before.st_mode):
            raise SnapshotError("Snapshot must be a regular file without symlinks")
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        with os.fdopen(os.open(path, flags), "r", encoding="utf-8") as stream:
            opened = os.fstat(stream.fileno())
            if (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino):
                raise SnapshotError("Snapshot changed while opening")
            files = read_selected(stream, snapshot_id, select)
        with self._materialize(files, set(), workspace_parent) as root:
            yield root

    def capture(self, source: Path, paths: Iterable[str]) -> Snapshot:
        """Capture explicit selected files; declaration expansion belongs to the caller.

        Paths are filtered using the run's managed/exclusion rules before reading.
        Only selected files and their ancestors are inspected, never unrelated trees.
        """
        source = Path(source)
        files = {}
        try:
            _directory(source)
            for path in paths:
                validate_relative_path(path)
                if self._rules.excludes(path) or not self._rules.managed(path):
                    continue
                files[path] = _read_file(source, path)
        except (OSError, ValueError) as exc:
            raise SnapshotError(f"Cannot capture {source}: {exc}") from exc
        if not files:
            raise SnapshotError(f"No managed files in {source}; rules: {self._rules.description}")
        return self.save(build_snapshot(files))

    def _check_exclusions(self, snapshot: Snapshot) -> None:
        conflicts = [path for path in snapshot.files if self._rules.excludes(path)]
        if conflicts:
            raise SnapshotError(
                f"Exclusion rules conflict with existing snapshot files: {conflicts}"
            )

    def view(self, snapshot: Snapshot, scope: ScopeGuard) -> ScopeView:
        _validate_snapshot(snapshot)
        return ScopeView(
            snapshot.snapshot_id,
            {path: state.content for path, state in _visible(snapshot, scope).items()},
        )

    @contextmanager
    def _materialize(
        self,
        files: Mapping[str, FileState],
        readonly: set[str],
        workspace_parent: Path | None,
    ) -> Iterator[Path]:
        with tempfile.TemporaryDirectory(prefix="corsi-", dir=workspace_parent) as directory:
            root = Path(directory)
            try:
                for path, state in files.items():
                    _write_file(root, path, state, readonly=path in readonly)
                if _scan(root) != files:
                    raise SnapshotError(f"Materialization read-back mismatch: {root}")
            except (OSError, ValueError) as exc:
                raise SnapshotError(f"Cannot materialize snapshot in {root}: {exc}") from exc
            yield root

    @contextmanager
    def materialize(
        self, snapshot: Snapshot, *, workspace_parent: Path | None = None
    ) -> Iterator[Path]:
        """Own a complete temporary runtime directory for the duration of the context."""
        _validate_snapshot(snapshot)
        with self._materialize(snapshot.files, set(), workspace_parent) as root:
            yield root

    @contextmanager
    def edit(
        self,
        parent: Snapshot,
        scope: ScopeGuard,
        *,
        workspace_parent: Path | None = None,
    ) -> Iterator[CandidateDirectory]:
        _validate_snapshot(parent)
        self._check_exclusions(parent)
        visible = _visible(parent, scope)
        readonly = {path for path in visible if scope.resolve(path) == FileAccess.READONLY}
        with self._materialize(visible, readonly, workspace_parent) as root:
            yield CandidateDirectory(root, parent.snapshot_id, scope)

    def create_candidate(
        self, parent: Snapshot, workspace: CandidateDirectory, *, validate=None
    ) -> CandidateResult:
        """Validate all actual changes before assembling or publishing a candidate."""
        _validate_snapshot(parent)
        if workspace.parent_id != parent.snapshot_id:
            raise SnapshotError("Candidate workspace belongs to a different parent")
        self._check_exclusions(parent)
        visible = _visible(parent, workspace.scope, warn=False)
        try:
            after = _scan(workspace.path, self._rules)
        except (OSError, ValueError) as exc:
            raise SnapshotError(f"Cannot scan candidate {workspace.path}: {exc}") from exc
        diff = actual_diff(visible, after)
        violations = workspace.scope.violations(diff)
        unmanaged = tuple(
            change.path
            for change in diff
            if change.kind == "added" and not self._rules.managed(change.path)
        )
        if violations or unmanaged:
            raise ScopeViolation(
                (*unmanaged, *(item.path for item in violations)),
                violations=violations,
                unmanaged_paths=unmanaged,
            )
        if not diff:
            return CandidateResult(None, ())
        combined = {path: state for path, state in parent.files.items() if path not in visible}
        combined.update(after)
        if validate is not None:
            validate(MappingProxyType(combined))
        return CandidateResult(self.save(build_snapshot(combined, parent=parent)), diff)


# Deprecated exception import.
SurfaceViolation = ScopeViolation
