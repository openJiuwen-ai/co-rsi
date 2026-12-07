from __future__ import annotations

import hashlib
from pathlib import Path


def test_prepare_hybrid_workspace_p2_mock_validation_and_val32_test_parity(tmp_path: Path) -> None:
    from experiments.model_harness_rsi.hybrid_coevolution.local_corpus_benchmark import prepare_local_corpus_hotpotqa

    dir_16 = tmp_path / "ds16"
    dir_32 = tmp_path / "ds32"
    cache_root = tmp_path / "cache"
    prepare_local_corpus_hotpotqa(
        dir_16, cache_root=cache_root, counts={"train": 4, "val": 2, "test": 4}, seed=42, mock=True
    )
    prepare_local_corpus_hotpotqa(
        dir_32, cache_root=cache_root, counts={"train": 4, "val": 4, "test": 4}, seed=42, mock=True
    )

    assert len((dir_32 / "val.jsonl").read_text(encoding="utf-8").splitlines()) >= 1
    sha16 = hashlib.sha256((dir_16 / "test.jsonl").read_bytes()).hexdigest()
    sha32 = hashlib.sha256((dir_32 / "test.jsonl").read_bytes()).hexdigest()
    assert sha16 == sha32

