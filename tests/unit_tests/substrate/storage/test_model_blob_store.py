from __future__ import annotations

import json
from pathlib import Path

from corsi.contracts.model_rsi import ModelRef
from corsi.substrate.storage.blob_store import (
    BlobStore,
    ModelCatalog,
)


def test_blob_store_immutability_verification_and_catalog_pruning(tmp_path: Path):
    blob_store = BlobStore(tmp_path / "blobs")
    catalog = ModelCatalog(tmp_path / "model_catalog.json", blob_store=blob_store)

    created_refs: list[ModelRef] = []
    for idx, (slice_a, slice_b) in enumerate([(0.90, 0.50), (0.55, 0.92), (0.40, 0.41), (0.42, 0.43)]):
        src = tmp_path / f"src-{idx}"
        src.mkdir()
        (src / "weights.json").write_text(json.dumps({"idx": idx}), encoding="utf-8")
        sha, size = blob_store.put_directory(src)
        resolved = blob_store.resolve(sha, verify=True)
        assert (resolved / "weights.json").is_file()
        ref = ModelRef(
            model_id=f"model-{idx}",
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
        created_refs.append(ref)
        catalog.register(
            ref,
            snapshot_id=f"{idx:064x}",
            promoted=(idx in (0, 1)),
        )

    view = catalog.read_view()
    specialists = view.select_complementary(
        ("category:permission_boundary", "category:tool_selection"), top_k=2
    )
    assert {e.model_ref.model_id for e in specialists} == {"model-0", "model-1"}

    # Keep only 1 latest rejected blob -> model-2 (older rejected) is pruned, model-0/1/3 kept!
    removed = catalog.prune_rejected_blobs(keep_latest_rejected=1)
    assert removed == (created_refs[2].blob_sha256,)
    assert blob_store.exists(created_refs[0].blob_sha256)
    assert blob_store.exists(created_refs[1].blob_sha256)
    assert blob_store.exists(created_refs[3].blob_sha256)

