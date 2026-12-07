from __future__ import annotations

import pytest

from corsi.contracts.model_rsi import ModelRef
from corsi.contracts.models import FileState
from corsi.substrate.storage.blob_store import (
    LightweightSnapshotViolation,
    validate_lightweight_model_workspace,
)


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
        validate_lightweight_model_workspace(
            {"model/model.safetensors": FileState(b"raw-weights")}
        )

    with pytest.raises(LightweightSnapshotViolation, match="exceeds lightweight snapshot limit"):
        validate_lightweight_model_workspace(
            {"data_pool/huge_blob.dat": FileState(b"x" * (1024 * 1024 + 16))}
        )

