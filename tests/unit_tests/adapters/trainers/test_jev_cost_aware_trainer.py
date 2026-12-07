from __future__ import annotations

from pathlib import Path

from corsi.adapters.trainers.jev_trainer import JevDecisionTrainerAdapter
from corsi.contracts.model_rsi import ModelRef, TrainRecipeConfig
from corsi.substrate.storage.blob_store import BlobStore


def test_jev_trainer_cost_aware_rl_preserves_reward_margins(tmp_path: Path) -> None:
    blob_dir = tmp_path / "blobs"
    store = BlobStore(blob_dir)
    trainer = JevDecisionTrainerAdapter(blob_store_dir=blob_dir, engine="portable_jev")

    seed_ref = ModelRef(
        model_id="seed", base_model="portable-jev-seed", format="portable_json_weights"
    )
    base_sample = {
        "sample_id": "s1",
        "category": "jev_before_final",
        "prompt": "Task: verify grounding of multi-hop evidence",
        "candidates": ["accept: verified", "continue: retrieve more"],
        "gold_index": 0,
    }
    cfg = TrainRecipeConfig(
        method="jev_candidate_rl",
        learning_rate=5e-2,
        max_steps=4,
        global_batch_size=1,
        rl_sft_replay_coef=0.0,
        rl_kl_ref_coef=0.0,
    )

    res_low = trainer.train(
        parent_ref=seed_ref,
        records=[{**base_sample, "candidate_rewards": [0.9, 0.0]}],
        recipe_config=cfg,
        output_model_id="m_low",
    )
    res_high = trainer.train(
        parent_ref=seed_ref,
        records=[{**base_sample, "candidate_rewards": [1.5, -0.5]}],
        recipe_config=cfg,
        output_model_id="m_high",
    )
    assert res_low.metrics["executed_steps"] == 4
    assert res_high.metrics["executed_steps"] == 4

    w_low = trainer._load_portable_weights(res_low.model_ref, feature_dim=512)["option_bias"]
    w_high = trainer._load_portable_weights(res_high.model_ref, feature_dim=512)["option_bias"]
    # Higher reward margin [1.5, -0.5] (delta=2.0) must drive a strictly larger bias update than [0.9, 0.0] (delta=0.9).
    assert (w_high[0] - w_high[1]) > (w_low[0] - w_low[1]) * 1.5

