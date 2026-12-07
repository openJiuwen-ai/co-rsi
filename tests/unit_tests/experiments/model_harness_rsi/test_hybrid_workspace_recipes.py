from __future__ import annotations

import json


def test_prepare_hybrid_workspace_isolates_group_blob_stores(tmp_path) -> None:
    import yaml

    from experiments.model_harness_rsi.hybrid_coevolution.prepare_hybrid_workspace import build_recipes

    ds_dir = tmp_path / "ds"
    ds_dir.mkdir()
    for split in ("train", "val", "test"):
        (ds_dir / f"{split}.jsonl").write_text('{"task_id":"t1"}\n', encoding="utf-8")
    manifest = ds_dir / "manifest.json"
    manifest.write_text("{}", encoding="utf-8")
    pool_dir = tmp_path / "pool"
    pool_dir.mkdir()
    seed_dir = tmp_path / "work" / "workspace_seed"
    seed_dir.mkdir(parents=True)

    recipes = build_recipes(
        tmp_path / "work",
        benchmark_name="bfcl_v3_multi_turn",
        primary_manifest=manifest,
        ood_manifest=None,
        pool_dir=pool_dir,
        jev_backend="portable_jev",
        trainer_engine="portable_jev",
        use_mock_benchmark=True,
        strategy="p2",
    )
    meta = json.loads((tmp_path / "work" / "ablation_manifest.json").read_text(encoding="utf-8"))
    assert len(set(meta["blob_stores"].values())) == len(recipes)
    g2_cfg = yaml.safe_load(recipes["G2"].read_text(encoding="utf-8"))
    g3_cfg = yaml.safe_load(recipes["G3"].read_text(encoding="utf-8"))
    assert g2_cfg["target"]["adapter"]["config"]["blob_store_dir"] != g3_cfg["target"]["adapter"]["config"]["blob_store_dir"]
    assert g2_cfg["trainer"]["config"]["blob_store_dir"] == g2_cfg["target"]["adapter"]["config"]["blob_store_dir"]
    assert g3_cfg["orchestrator"]["config"]["stages"][0]["operators"]["filter"]["config"]["require_all_hooks_enabled"] is True

