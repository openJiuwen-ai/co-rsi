"""Content-addressed read-only blob store, lightweight workspace guard, and run model catalog."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import tempfile
import time
from collections.abc import Mapping
from pathlib import Path

from filelock import FileLock

from corsi.contracts.model_rsi import ModelCatalogEntry, ModelRef
from corsi.contracts.models import FileState
from corsi.substrate.storage._archive_storage import durable_publish, encode_json

FORBIDDEN_SNAPSHOT_EXTENSIONS: tuple[str, ...] = (
    ".safetensors",
    ".bin",
    ".pt",
    ".pth",
    ".ckpt",
    ".gguf",
    ".onnx",
    ".h5",
)
MAX_WORKSPACE_BINARY_BYTES: int = 1024 * 1024  # 1 MiB
MAX_CHECKPOINT_REF_BYTES: int = 16 * 1024  # 16 KiB (typical ModelRef JSON is < 1 KiB)


class LightweightSnapshotViolation(ValueError):
    """Candidate workspace attempted to embed raw model weights instead of a ModelRef."""


def validate_lightweight_model_workspace(files: Mapping[str, FileState | bytes]) -> None:
    """Enforce Rule 1: snapshots never embed raw model binaries or oversized weight blobs."""
    for rel_path, entry in files.items():
        raw = entry.content if isinstance(entry, FileState) else bytes(entry)
        lower = rel_path.lower()
        if any(lower.endswith(ext) for ext in FORBIDDEN_SNAPSHOT_EXTENSIONS):
            raise LightweightSnapshotViolation(
                f"Raw weight file {rel_path!r} is forbidden inside Snapshot; "
                "store weights in BlobStore and reference via model/checkpoint_ref.json"
            )
        if len(raw) > MAX_WORKSPACE_BINARY_BYTES:
            raise LightweightSnapshotViolation(
                f"Workspace file {rel_path!r} ({len(raw)} bytes) exceeds lightweight snapshot "
                f"limit ({MAX_WORKSPACE_BINARY_BYTES} bytes)"
            )
        if rel_path.endswith("checkpoint_ref.json"):
            if len(raw) > MAX_CHECKPOINT_REF_BYTES:
                raise LightweightSnapshotViolation(
                    f"{rel_path!r} ({len(raw)} bytes) exceeds ModelRef pointer cap"
                )
            ModelRef.from_bytes(raw)


def _directory_manifest_and_digest(source_dir: Path) -> tuple[str, int, list[tuple[str, Path]]]:
    if not source_dir.is_dir():
        raise FileNotFoundError(f"Blob source directory does not exist: {source_dir}")
    entries: list[tuple[str, Path]] = []
    for root, dirs, filenames in os.walk(source_dir, followlinks=False):
        dirs.sort()
        rel_root = Path(root).relative_to(source_dir)
        for name in sorted(filenames):
            full = Path(root) / name
            if full.is_symlink():
                raise ValueError(f"Symlinks are forbidden inside BlobStore payloads: {full}")
            rel = (rel_root / name).as_posix() if rel_root != Path(".") else name
            entries.append((rel, full))
    if not entries:
        raise ValueError(f"Blob source directory is empty: {source_dir}")

    hasher = hashlib.sha256()
    total_bytes = 0
    for rel, full in entries:
        data = full.read_bytes()
        total_bytes += len(data)
        file_sha = hashlib.sha256(data).hexdigest()
        hasher.update(f"{rel}\0{len(data)}\0{file_sha}\n".encode("utf-8"))
    return hasher.hexdigest(), total_bytes, entries


def _mark_readonly(tree: Path) -> None:
    if os.name != "posix":
        return
    for root, dirs, filenames in os.walk(tree, followlinks=False):
        for name in filenames:
            target = Path(root) / name
            mode = target.stat().st_mode
            os.chmod(target, mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))
        for dname in dirs:
            dpath = Path(root) / dname
            os.chmod(dpath, stat.S_IRUSR | stat.S_IXUSR | stat.S_IRGRP | stat.S_IXGRP)


def _make_writable_for_remove(tree: Path) -> None:
    if os.name != "posix" or not tree.exists():
        return
    os.chmod(tree, stat.S_IRWXU)
    for root, dirs, filenames in os.walk(tree, followlinks=False):
        os.chmod(root, stat.S_IRWXU)
        for dname in dirs:
            os.chmod(Path(root) / dname, stat.S_IRWXU)
        for name in filenames:
            os.chmod(Path(root) / name, stat.S_IRUSR | stat.S_IWUSR)


class BlobStore:
    """Immutable content-addressed store for model weights, LoRA adapters, and compiled datasets."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()
        self.objects_dir = self.root / "sha256"
        self.staging_dir = self.root / ".staging"
        self.objects_dir.mkdir(parents=True, exist_ok=True)
        self.staging_dir.mkdir(parents=True, exist_ok=True)

    def _slot(self, blob_sha256: str) -> Path:
        if (
            not isinstance(blob_sha256, str)
            or len(blob_sha256) != 64
            or any(c not in "0123456789abcdef" for c in blob_sha256)
        ):
            raise ValueError(f"Invalid blob sha256: {blob_sha256!r}")
        return self.objects_dir / blob_sha256[:2] / blob_sha256

    def exists(self, blob_sha256: str) -> bool:
        slot = self._slot(blob_sha256)
        return (slot / ".blob-manifest.json").is_file()

    def put_directory(self, source_dir: str | Path) -> tuple[str, int]:
        """Atomically publish a directory into the read-only content-addressed store."""
        source = Path(source_dir).resolve()
        digest, total_bytes, entries = _directory_manifest_and_digest(source)
        slot = self._slot(digest)
        if (slot / ".blob-manifest.json").is_file():
            return digest, total_bytes

        slot.parent.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=f"{digest[:12]}-", dir=str(self.staging_dir)))
        try:
            manifest_files = {}
            for rel, full in entries:
                dest = staging / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                data = full.read_bytes()
                dest.write_bytes(data)
                manifest_files[rel] = dict(
                    size=len(data), sha256=hashlib.sha256(data).hexdigest()
                )
            manifest = dict(
                schema_version=1,
                blob_sha256=digest,
                total_bytes=total_bytes,
                files=manifest_files,
            )
            (staging / ".blob-manifest.json").write_bytes(encode_json(manifest))
            _mark_readonly(staging)
            try:
                staging.rename(slot)
            except FileExistsError:
                _make_writable_for_remove(staging)
                shutil.rmtree(staging, ignore_errors=True)
            else:
                staging = None
        finally:
            if staging is not None and staging.exists():
                _make_writable_for_remove(staging)
                shutil.rmtree(staging, ignore_errors=True)
        return digest, total_bytes

    def put_bytes(self, content: bytes, *, filename: str = "payload.bin") -> tuple[str, int]:
        """Store a single byte payload inside an immutable blob directory."""
        if "/" in filename or "\\" in filename or filename.startswith("."):
            raise ValueError(f"Invalid blob filename: {filename!r}")
        temp = Path(tempfile.mkdtemp(prefix="bytes-", dir=str(self.staging_dir)))
        try:
            (temp / filename).write_bytes(content)
            return self.put_directory(temp)
        finally:
            shutil.rmtree(temp, ignore_errors=True)

    def resolve(self, blob_sha256: str, *, verify: bool = False) -> Path:
        """Return the immutable local path for `blob_sha256`, optionally verifying file hashes."""
        slot = self._slot(blob_sha256)
        manifest_path = slot / ".blob-manifest.json"
        if not manifest_path.is_file():
            raise FileNotFoundError(f"Missing blob in BlobStore: {blob_sha256}")
        if verify:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if manifest.get("blob_sha256") != blob_sha256:
                raise ValueError(f"Corrupted blob manifest identity: {blob_sha256}")
            for rel, meta in manifest.get("files", {}).items():
                fpath = slot / rel
                if not fpath.is_file():
                    raise ValueError(f"Blob {blob_sha256} missing file {rel!r}")
                actual = hashlib.sha256(fpath.read_bytes()).hexdigest()
                if actual != meta["sha256"]:
                    raise ValueError(f"Blob {blob_sha256} checksum mismatch on {rel!r}")
        return slot

    def list_blobs(self) -> tuple[str, ...]:
        found: list[str] = []
        if not self.objects_dir.exists():
            return ()
        for prefix_dir in sorted(self.objects_dir.iterdir()):
            if not prefix_dir.is_dir():
                continue
            for slot in sorted(prefix_dir.iterdir()):
                if (slot / ".blob-manifest.json").is_file():
                    found.append(slot.name)
        return tuple(found)

    def prune_unreferenced(self, keep_shas: set[str]) -> tuple[str, ...]:
        """Remove unreferenced candidate blobs while retaining promoted & merge-pool blobs."""
        removed: list[str] = []
        for sha in self.list_blobs():
            if sha in keep_shas:
                continue
            slot = self._slot(sha)
            _make_writable_for_remove(slot)
            shutil.rmtree(slot)
            removed.append(sha)
        return tuple(removed)


class ReadOnlyModelCatalog:
    """Read-only projection exposed to Diagnose and Optimize operators."""

    def __init__(
        self,
        entries: tuple[ModelCatalogEntry, ...],
        blob_store: BlobStore | None = None,
    ) -> None:
        self._entries = tuple(entries)
        self._by_id = {entry.model_ref.model_id: entry for entry in self._entries}
        self._by_snapshot = {
            entry.snapshot_id: entry for entry in self._entries if entry.snapshot_id is not None
        }
        self._blob_store = blob_store

    def list_entries(self, *, promoted_only: bool = False) -> tuple[ModelCatalogEntry, ...]:
        if promoted_only:
            return tuple(e for e in self._entries if e.promoted)
        return self._entries

    def get(self, model_id: str) -> ModelCatalogEntry | None:
        return self._by_id.get(model_id)

    def get_by_snapshot(self, snapshot_id: str) -> ModelCatalogEntry | None:
        return self._by_snapshot.get(snapshot_id)

    def select_complementary(
        self,
        slice_keys: tuple[str, ...],
        *,
        top_k: int = 2,
        include_unpromoted: bool = True,
    ) -> tuple[ModelCatalogEntry, ...]:
        """Pick distinct historical models maximizing specialized slice coverage for merging."""
        pool = [
            e
            for e in self._entries
            if (include_unpromoted or e.promoted) and e.model_ref.slice_scores_summary
        ]
        if not pool or top_k <= 0:
            return ()
        selected: list[ModelCatalogEntry] = []
        seen_ids: set[str] = set()
        target_slices = list(slice_keys) or sorted(
            {k for e in pool for k in e.model_ref.slice_scores_summary}
        )
        for skey in target_slices:
            ranked = sorted(
                pool,
                key=lambda e: (
                    e.model_ref.slice_scores_summary.get(skey, -1.0),
                    1 if e.promoted else 0,
                    e.recorded_at,
                ),
                reverse=True,
            )
            for candidate in ranked:
                mid = candidate.model_ref.model_id
                if mid not in seen_ids:
                    selected.append(candidate)
                    seen_ids.add(mid)
                    break
            if len(selected) >= top_k:
                break
        if len(selected) < top_k:
            for candidate in reversed(pool):
                mid = candidate.model_ref.model_id
                if mid not in seen_ids:
                    selected.append(candidate)
                    seen_ids.add(mid)
                if len(selected) >= top_k:
                    break
        return tuple(selected[:top_k])

    def resolve_blob_path(self, blob_sha256: str) -> Path:
        if self._blob_store is None:
            raise RuntimeError("BlobStore is not bound to this ModelCatalog view")
        return self._blob_store.resolve(blob_sha256)


class ModelCatalog:
    """Substrate-managed durable registry of historical models across branches of a run."""

    def __init__(self, catalog_path: str | Path, blob_store: BlobStore | None = None) -> None:
        self.path = Path(catalog_path).resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.blob_store = blob_store

    def _load_raw(self) -> list[ModelCatalogEntry]:
        if not self.path.is_file():
            return []
        payload = json.loads(self.path.read_text(encoding="utf-8"))
        return [ModelCatalogEntry.from_dict(row) for row in payload.get("entries", [])]

    def _save_raw(self, entries: list[ModelCatalogEntry]) -> None:
        payload = dict(
            schema_version=1,
            entries=[entry.to_dict() for entry in entries],
        )
        durable_publish(self.path, encode_json(payload), replace=True)

    def register(
        self,
        model_ref: ModelRef,
        *,
        snapshot_id: str | None = None,
        attempt_id: str | None = None,
        promoted: bool = False,
        val_metrics: dict[str, float] | None = None,
    ) -> ModelCatalogEntry:
        with FileLock(str(self.path) + ".lock"):
            entries = self._load_raw()
            now = time.time()
            updated: list[ModelCatalogEntry] = []
            replaced = False
            new_entry = ModelCatalogEntry(
                model_ref=model_ref,
                snapshot_id=snapshot_id,
                attempt_id=attempt_id,
                promoted=promoted,
                val_metrics=dict(val_metrics or {}),
                recorded_at=now,
            )
            for existing in entries:
                if existing.model_ref.model_id == model_ref.model_id:
                    merged = ModelCatalogEntry(
                        model_ref=model_ref,
                        snapshot_id=snapshot_id or existing.snapshot_id,
                        attempt_id=attempt_id or existing.attempt_id,
                        promoted=promoted or existing.promoted,
                        val_metrics=dict(val_metrics) if val_metrics is not None else existing.val_metrics,
                        recorded_at=existing.recorded_at or now,
                    )
                    updated.append(merged)
                    new_entry = merged
                    replaced = True
                else:
                    updated.append(existing)
            if not replaced:
                updated.append(new_entry)
            self._save_raw(updated)
            return new_entry

    def bind_snapshot(
        self,
        model_id: str,
        snapshot_id: str,
        *,
        attempt_id: str | None = None,
    ) -> None:
        with FileLock(str(self.path) + ".lock"):
            entries = self._load_raw()
            changed = False
            updated: list[ModelCatalogEntry] = []
            for entry in entries:
                if entry.model_ref.model_id == model_id:
                    updated.append(
                        ModelCatalogEntry(
                            model_ref=entry.model_ref,
                            snapshot_id=snapshot_id,
                            attempt_id=attempt_id or entry.attempt_id,
                            promoted=entry.promoted,
                            val_metrics=entry.val_metrics,
                            recorded_at=entry.recorded_at,
                        )
                    )
                    changed = True
                else:
                    updated.append(entry)
            if changed:
                self._save_raw(updated)

    def mark_promoted(
        self,
        snapshot_id: str,
        val_metrics: dict[str, float] | None = None,
        *,
        keep_rejected_for_merge: int | None = None,
    ) -> None:
        with FileLock(str(self.path) + ".lock"):
            entries = self._load_raw()
            updated: list[ModelCatalogEntry] = []
            for entry in entries:
                if entry.snapshot_id == snapshot_id:
                    updated.append(
                        ModelCatalogEntry(
                            model_ref=entry.model_ref,
                            snapshot_id=entry.snapshot_id,
                            attempt_id=entry.attempt_id,
                            promoted=True,
                            val_metrics=dict(val_metrics or entry.val_metrics),
                            recorded_at=entry.recorded_at,
                        )
                    )
                else:
                    updated.append(entry)
            self._save_raw(updated)
        if keep_rejected_for_merge is not None and self.blob_store is not None:
            self.prune_rejected_blobs(keep_latest_rejected=keep_rejected_for_merge)

    def prune_rejected_blobs(self, *, keep_latest_rejected: int = 3) -> tuple[str, ...]:
        if self.blob_store is None:
            return ()
        entries = self._load_raw()
        keep_shas: set[str] = set()
        rejected_with_blobs: list[ModelCatalogEntry] = []
        for entry in entries:
            sha = entry.model_ref.blob_sha256
            if sha is None:
                continue
            if entry.promoted:
                keep_shas.add(sha)
            else:
                rejected_with_blobs.append(entry)
        for entry in rejected_with_blobs[-keep_latest_rejected:] if keep_latest_rejected > 0 else ():
            if entry.model_ref.blob_sha256:
                keep_shas.add(entry.model_ref.blob_sha256)
        return self.blob_store.prune_unreferenced(keep_shas)

    def read_view(self) -> ReadOnlyModelCatalog:
        return ReadOnlyModelCatalog(tuple(self._load_raw()), blob_store=self.blob_store)
