# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Consolidated V1 leaf-deduplicated BlobStore, ModelCatalog, PinRegistry, and lightweight snapshot guard contracts."""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

from corsi.contracts.model_rsi import ModelRef
from corsi.contracts.models import FileState
from corsi.substrate.storage.blob_store import (
    BlobIntegrityError,
    BlobStore,
    LightweightSnapshotViolation,
    ModelCatalog,
    validate_lightweight_model_workspace,
)

pytestmark = pytest.mark.unit


def _make_model_ref(model_id: str, sha: str, size: int, slice_a: float, slice_b: float) -> ModelRef:
    return ModelRef(
        model_id=model_id,
        base_model="Qwen/Qwen3.5-4B",
        format="portable_json_weights",
        blob_sha256=sha,
        blob_size_bytes=size,
        lineage_op="jev_ce_sft",
        slice_scores_summary={
            "category:permission_boundary": slice_a,
            "category:tool_selection": slice_b,
        },
    )


def test_v1_layout_pure_views_and_leaf_deduplication_across_versions(tmp_path: Path) -> None:
    store = BlobStore(tmp_path / "blobs")
    assert store.store_dir == store.root / ".corsi-store"
    assert store.leaves_dir == store.store_dir / "leaves" / "sha256"
    assert store.manifests_dir == store.store_dir / "manifests" / "sha256"
    assert store.view_markers_dir == store.store_dir / "view-markers"
    assert store.staging_dir == store.store_dir / "staging"
    assert store.views_dir == store.root / "views" / "sha256"

    v1_dir = tmp_path / "v1"
    (v1_dir / "sub").mkdir(parents=True)
    (v1_dir / "config.json").write_text('{"version": 1}', encoding="utf-8")
    (v1_dir / "shard-001.bin").write_bytes(b"shared-shard-payload-" * 1024)
    (v1_dir / "sub" / "run.sh").write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
    os.chmod(v1_dir / "sub" / "run.sh", 0o755)

    sha1, size1 = store.put_directory(v1_dir)
    assert store.exists(sha1)
    assert store.list_blobs() == (sha1,)

    view1 = store.resolve(sha1)
    assert view1 == store.views_dir / sha1[:2] / sha1
    assert (store.view_markers_dir / f"{sha1}.ready").is_file()

    # Pure model view: zero dotfiles inside views/sha256/<ab>/<sha>/
    view_names = [p.name for p in view1.rglob("*")]
    assert not any(name.startswith(".") for name in view_names)
    assert not (view1 / ".blob-manifest.json").exists()
    assert (view1 / "config.json").stat().st_mode & 0o222 == 0
    assert (view1 / "sub" / "run.sh").stat().st_mode & 0o111 != 0
    assert (view1 / "sub" / "run.sh").stat().st_mode & 0o222 == 0

    manifest1 = json.loads((store.manifests_dir / sha1[:2] / f"{sha1}.json").read_text(encoding="utf-8"))
    assert manifest1["schema_version"] == 1
    assert manifest1["layout"] == "manifest_leaves_v1"
    shard_leaf_sha = manifest1["files"]["shard-001.bin"]["sha256"]
    shard_leaf_path = store.leaves_dir / shard_leaf_sha[:2] / shard_leaf_sha
    shard_leaf_ino = shard_leaf_path.stat().st_ino

    # Version 2 changes only config.json while keeping shard-001.bin & sub/run.sh identical.
    v2_dir = tmp_path / "v2"
    (v2_dir / "sub").mkdir(parents=True)
    (v2_dir / "config.json").write_text('{"version": 2}', encoding="utf-8")
    (v2_dir / "shard-001.bin").write_bytes(b"shared-shard-payload-" * 1024)
    (v2_dir / "sub" / "run.sh").write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
    os.chmod(v2_dir / "sub" / "run.sh", 0o755)

    sha2, size2 = store.put_directory(v2_dir)
    assert sha2 != sha1
    assert size2 == size1

    # Unchanged shard leaf was reused in place without rewriting.
    assert shard_leaf_path.stat().st_ino == shard_leaf_ino
    all_leaves = [p for p in store.leaves_dir.rglob("*") if p.is_file()]
    assert len(all_leaves) == 4  # config v1, config v2, shared shard, shared run.sh

    # Pruning v1 removes config v1 leaf while preserving shared leaves used by v2.
    removed = store.prune_unreferenced({sha2})
    assert removed == (sha1,)
    assert not store.exists(sha1)
    assert not view1.exists()
    assert not (store.view_markers_dir / f"{sha1}.ready").exists()
    assert shard_leaf_path.is_file()
    remaining_leaves = [p for p in store.leaves_dir.rglob("*") if p.is_file()]
    assert len(remaining_leaves) == 3
    assert json.loads((store.resolve(sha2) / "config.json").read_text(encoding="utf-8")) == {"version": 2}


def test_model_catalog_and_cross_run_pins_protect_shared_blobs(tmp_path: Path) -> None:
    blob_store_a = BlobStore(tmp_path / "blobs", run_id="run-a")
    catalog_a = ModelCatalog(tmp_path / "run_a" / "model_catalog.json", blob_store=blob_store_a)

    created_refs: list[ModelRef] = []
    for idx, (slice_a, slice_b) in enumerate([(0.90, 0.50), (0.55, 0.92), (0.40, 0.41), (0.42, 0.43)]):
        src = tmp_path / f"src-{idx}"
        src.mkdir()
        (src / "weights.json").write_text(json.dumps({"idx": idx}), encoding="utf-8")
        sha, size = blob_store_a.put_directory(src)
        ref = _make_model_ref(f"model-{idx}", sha, size, slice_a, slice_b)
        created_refs.append(ref)
        catalog_a.register(
            ref,
            snapshot_id=f"{idx:064x}",
            promoted=(idx == 0),
        )

    # Mark model-1 promoted via mark_promoted (should also register a PinRecord).
    catalog_a.mark_promoted(f"{1:064x}")

    view = catalog_a.read_view()
    specialists = view.select_complementary(("category:permission_boundary", "category:tool_selection"), top_k=2)
    assert {e.model_ref.model_id for e in specialists} == {"model-0", "model-1"}
    resolved_m0 = view.resolve_blob_path(created_refs[0].blob_sha256)
    assert json.loads((resolved_m0 / "weights.json").read_bytes()) == {"idx": 0}

    # Keep only 1 latest rejected blob -> model-2 (older rejected) is pruned, model-0/1/3 kept.
    removed = catalog_a.prune_rejected_blobs(keep_latest_rejected=1)
    assert removed == (created_refs[2].blob_sha256,)
    assert not blob_store_a.exists(created_refs[2].blob_sha256)
    assert blob_store_a.exists(created_refs[0].blob_sha256)
    assert blob_store_a.exists(created_refs[1].blob_sha256)
    assert blob_store_a.exists(created_refs[3].blob_sha256)

    # A second run (run-b) sharing the same BlobStore cannot prune run-a's promoted blobs!
    blob_store_b = BlobStore(tmp_path / "blobs", run_id="run-b")
    catalog_b = ModelCatalog(tmp_path / "run_b" / "model_catalog.json", blob_store=blob_store_b)
    src_b = tmp_path / "src-b"
    src_b.mkdir()
    (src_b / "weights.json").write_text('{"idx": "b"}', encoding="utf-8")
    sha_b, size_b = blob_store_b.put_directory(src_b)
    catalog_b.register(_make_model_ref("model-b", sha_b, size_b, 0.2, 0.2), snapshot_id=f"{99:064x}", promoted=False)

    pruned_by_b = catalog_b.prune_rejected_blobs(keep_latest_rejected=0)
    assert sha_b in pruned_by_b
    assert blob_store_b.exists(created_refs[0].blob_sha256)
    assert blob_store_b.exists(created_refs[1].blob_sha256)

    # Direct prune_unreferenced({}) also respects PinRegistry until pins are removed.
    assert blob_store_b.prune_unreferenced(set()) == ()
    blob_store_a.pins.unpin_owner("model:model-0", run_id="run-a")
    blob_store_a.pins.unpin_owner("model:model-1", run_id="run-a")
    final_removed = blob_store_b.prune_unreferenced(set())
    assert set(final_removed) == {created_refs[0].blob_sha256, created_refs[1].blob_sha256}
    assert blob_store_b.list_blobs() == ()


def test_blob_store_detects_view_leaf_and_manifest_corruption_and_heals_partial_view(tmp_path: Path) -> None:
    store = BlobStore(tmp_path / "blobs")
    source = tmp_path / "source"
    source.mkdir()
    weights = source / "weights.json"
    weights.write_bytes(b'{"weight": 1}')
    sha, size = store.put_directory(source)
    assert store.put_directory(source) == (sha, size)

    weights.write_bytes(b'{"weight": 2}')
    view_dir = store.resolve(sha)
    published = view_dir / weights.name
    assert published.read_bytes() == b'{"weight": 1}'
    assert published.stat().st_mode & 0o222 == 0

    # Replace view file without touching any hardlinked leaf -> default verify=True catches it.
    os.chmod(view_dir, stat.S_IRWXU)
    published.unlink()
    published.write_bytes(b'{"weight": 3}')
    os.chmod(view_dir, 0o555)
    with pytest.raises(BlobIntegrityError, match=r"checksum mismatch.*weights\.json") as view_exc:
        store.resolve(sha)
    assert view_exc.value.blob_sha256 == sha
    assert view_exc.value.rel_path == "weights.json"

    catalog = ModelCatalog(tmp_path / "catalog.json", blob_store=store)
    with pytest.raises(BlobIntegrityError, match=r"checksum mismatch.*weights\.json"):
        catalog.read_view().resolve_blob_path(sha)

    # Simulate interrupted view assembly: remove .ready marker -> resolve() cleans and rebuilds from leaf.
    marker = store.view_markers_dir / f"{sha}.ready"
    marker.unlink()
    os.chmod(view_dir, stat.S_IRWXU)
    (view_dir / "stale.tmp").write_bytes(b"partial")

    healed_dir = store.resolve(sha)
    assert healed_dir == view_dir
    assert (healed_dir / "weights.json").read_bytes() == b'{"weight": 1}'
    assert not (healed_dir / "stale.tmp").exists()
    assert marker.is_file()

    # Tamper underlying leaf directly -> detected on resolve(verify=True).
    manifest_path = store.manifests_dir / sha[:2] / f"{sha}.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    leaf_sha = manifest["files"]["weights.json"]["sha256"]
    leaf_path = store.leaves_dir / leaf_sha[:2] / leaf_sha
    leaf_path.chmod(0o644)
    leaf_path.write_bytes(b'{"weight": 9}')
    with pytest.raises(BlobIntegrityError, match=r"checksum mismatch.*weights\.json"):
        store.resolve(sha)

    # Missing leaf -> detected as missing file.
    leaf_path.unlink()
    with pytest.raises(BlobIntegrityError, match=r"missing file.*weights\.json"):
        store.resolve(sha)

    # Tamper manifest digest -> detected as corrupted manifest identity.
    manifest["blob_sha256"] = "0" * 64
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(BlobIntegrityError, match="Corrupted blob manifest identity"):
        store.resolve(sha)


def test_put_directory_rejects_symlinks_and_empty_dirs_and_put_bytes_works(tmp_path: Path) -> None:
    store = BlobStore(tmp_path / "blobs")

    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    with pytest.raises(ValueError, match="empty"):
        store.put_directory(empty_dir)

    with_empty_sub = tmp_path / "with_empty_sub"
    (with_empty_sub / "nested_empty").mkdir(parents=True)
    (with_empty_sub / "ok.txt").write_text("hi", encoding="utf-8")
    with pytest.raises(ValueError, match="Empty directory"):
        store.put_directory(with_empty_sub)

    target = tmp_path / "target.txt"
    target.write_text("secret", encoding="utf-8")
    sym_dir = tmp_path / "sym_dir"
    sym_dir.mkdir()
    (sym_dir / "link.txt").symlink_to(target)
    with pytest.raises(ValueError, match="Symlinks are forbidden"):
        store.put_directory(sym_dir)

    sha, size = store.put_bytes(b"hello-blob", filename="adapter.bin")
    assert size == len(b"hello-blob")
    assert (store.resolve(sha) / "adapter.bin").read_bytes() == b"hello-blob"


def test_blob_store_non_cow_hardlink_view_tamper_and_heal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("corsi.substrate.storage.blob_store.try_reflink", lambda *_: False)
    store = BlobStore(tmp_path / "blobs")
    source = tmp_path / "source"
    source.mkdir()
    weights = source / "weights.bin"
    weights.write_bytes(b"clean-weights-payload")
    sha, _ = store.put_directory(source)

    view_dir = store.resolve(sha)
    published = view_dir / "weights.bin"
    assert published.lstat().st_nlink >= 2

    os.chmod(view_dir, stat.S_IRWXU)
    published.unlink()
    published.write_bytes(b"view-only-tamper")
    os.chmod(view_dir, 0o555)
    with pytest.raises(BlobIntegrityError, match=r"checksum mismatch.*weights\.bin"):
        store.resolve(sha)

    marker = store.view_markers_dir / f"{sha}.ready"
    marker.unlink()
    healed = store.resolve(sha)
    assert (healed / "weights.bin").read_bytes() == b"clean-weights-payload"


def test_rule1_lightweight_snapshot_guard_blocks_raw_weights_and_accepts_model_ref():
    valid_ref = ModelRef(
        model_id="corsi-jev-4b-seed",
        base_model="Qwen/Qwen3.5-4B",
        format="hf_full_safetensors",
    )
    validate_lightweight_model_workspace(
        {
            "model/checkpoint_ref.json": FileState(valid_ref.to_bytes()),
            "recipe/data_mixture.yaml": FileState(b"weights:\n  tool_selection: 1.0\n"),
        }
    )

    with pytest.raises(LightweightSnapshotViolation, match="safetensors"):
        validate_lightweight_model_workspace({"model/model.safetensors": FileState(b"raw-weights")})

    with pytest.raises(LightweightSnapshotViolation, match="exceeds lightweight snapshot limit"):
        validate_lightweight_model_workspace({"data_pool/huge_blob.dat": FileState(b"x" * (1024 * 1024 + 16))})
