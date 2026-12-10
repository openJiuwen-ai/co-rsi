# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Unit tests for streaming hashing, reflink helpers, and PinRegistry."""

from __future__ import annotations

import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from corsi.substrate.storage.hashing import (
    host_boot_id,
    stream_copy_and_hash,
    stream_file_sha256,
    try_reflink,
)
from corsi.substrate.storage.pin_store import PinRegistry

pytestmark = pytest.mark.unit


def test_stream_hash_and_copy_match_sha256_and_reject_symlinks(tmp_path: Path) -> None:
    payload = b"0123456789abcdef" * 200_000  # ~3.2 MiB
    src = tmp_path / "source.bin"
    src.write_bytes(payload)
    expected = hashlib.sha256(payload).hexdigest()

    digest, size = stream_file_sha256(src, chunk_size=65536)
    assert digest == expected
    assert size == len(payload)

    dst = tmp_path / "copied.bin"
    copied_digest, copied_size = stream_copy_and_hash(src, dst, chunk_size=65536, fsync=False)
    assert (copied_digest, copied_size) == (expected, len(payload))
    assert dst.read_bytes() == payload

    link = tmp_path / "link.bin"
    link.symlink_to(src)
    with pytest.raises(ValueError, match="without symlinks"):
        stream_file_sha256(link)
    with pytest.raises(ValueError, match="without symlinks"):
        stream_copy_and_hash(link, tmp_path / "never.bin")


def test_try_reflink_preserves_contents_and_handles_existing_dst(tmp_path: Path) -> None:
    src = tmp_path / "orig.txt"
    src.write_bytes(b"immutable-source-bytes")
    dst = tmp_path / "cloned.txt"

    used_reflink = try_reflink(src, dst)
    if used_reflink:
        assert dst.read_bytes() == b"immutable-source-bytes"
        assert dst.stat().st_nlink == 1
        with pytest.raises(FileExistsError):
            try_reflink(src, dst)
    else:
        assert not dst.exists()

    link = tmp_path / "sym.txt"
    link.symlink_to(src)
    with pytest.raises(ValueError, match="without symlinks"):
        try_reflink(link, tmp_path / "other.txt")


def test_host_boot_id_returns_nonempty_or_none() -> None:
    boot = host_boot_id()
    assert boot is None or (isinstance(boot, str) and len(boot) > 0)


def test_pin_registry_idempotency_cross_run_isolation_and_concurrency(tmp_path: Path) -> None:
    registry = PinRegistry(tmp_path / ".corsi-store" / "pins.json", run_id="run-a")
    snap_a = "a" * 64
    blob_a = "b" * 64
    blob_b = "c" * 64

    p1 = registry.pin("snapshot", snap_a, reason="seed", owner="run:seed")
    p2 = registry.pin("snapshot", snap_a, reason="seed", owner="run:seed")
    assert p1.pin_id == p2.pin_id
    assert p1.created_at == p2.created_at

    registry.pin("blob", blob_a, reason="promoted", owner="model:m1", run_id="run-a")
    registry.pin("blob", blob_b, reason="promoted", owner="model:m2", run_id="run-b")

    assert registry.pinned_ids("blob", all_runs=True) == {blob_a, blob_b}
    assert registry.pinned_ids("blob", run_id="run-a", all_runs=False) == {blob_a}
    assert registry.pinned_ids("blob", run_id="run-b", all_runs=False) == {blob_b}

    assert registry.unpin_owner("model:m1", run_id="run-a") == 1
    assert registry.pinned_ids("blob", all_runs=True) == {blob_b}
    assert registry.unpin(p1.pin_id) is True
    assert registry.unpin(p1.pin_id) is False

    def worker(idx: int) -> None:
        PinRegistry(tmp_path / ".corsi-store" / "pins.json", run_id=f"run-{idx % 3}").pin(
            "blob",
            f"{idx:064x}",
            reason="evaluation",
            owner=f"eval-{idx}",
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(worker, range(16)))
    assert len(registry.pinned_ids("blob", all_runs=True)) == 17
