from __future__ import annotations

from pathlib import Path

import pytest

from corsi.adapters.trainers import (
    LLaMAFactoryTrainerAdapter,
    MockTrainerAdapter,
    UnsupportedTrainingKnobError,
)
from corsi.contracts.model_rsi import ModelRef, TrainRecipeConfig
from corsi.kernel.execution.supervisor import RecoverableExecutionError


def test_llamafactory_rejects_unsupported_recipe_before_training(tmp_path: Path):
    lf_trainer = LLaMAFactoryTrainerAdapter(blob_store_dir=str(tmp_path / "blobs"))
    with pytest.raises(UnsupportedTrainingKnobError, match="does not support method"):
        lf_trainer.validate_recipe_capabilities(TrainRecipeConfig(method="jev_candidate_rl"))
    with pytest.raises(UnsupportedTrainingKnobError, match="rl_group_size"):
        lf_trainer.validate_recipe_capabilities(
            TrainRecipeConfig(method="causal_sft", rl_group_size=16)
        )
    with pytest.raises(UnsupportedTrainingKnobError, match="extra_knobs"):
        lf_trainer.validate_recipe_capabilities(
            TrainRecipeConfig(method="causal_sft", extra_knobs={"silent_tinker_knob": 123})
        )


def test_mock_trainer_resumes_at_last_committed_checkpoint(tmp_path: Path):
    mock_trainer = MockTrainerAdapter(
        blob_store_dir=str(tmp_path / "blobs"),
        checkpoint_root=str(tmp_path / "ckpts"),
        save_every_steps=2,
        default_total_steps=6,
    )
    seed_ref = ModelRef(
        model_id="seed",
        base_model="Qwen/Qwen3.5-4B",
        format="portable_json_weights",
    )
    records = [{"sample_id": "s1", "prompt": "alpha", "gold_index": 1}]
    crash_cfg = TrainRecipeConfig(
        method="jev_ce_sft",
        max_steps=6,
        save_every_steps=2,
        extra_knobs={"simulate_crash_at_step": 3},
    )
    with pytest.raises(RecoverableExecutionError, match="step 3"):
        mock_trainer.train(
            parent_ref=seed_ref,
            records=records,
            recipe_config=crash_cfg,
            output_model_id="gen-1",
        )
    # Second invocation with identical job fingerprint resumes from step 2 and finishes step 6!
    resumed = mock_trainer.train(
        parent_ref=seed_ref,
        records=records,
        recipe_config=crash_cfg,
        output_model_id="gen-1",
    )
    assert resumed.resumed_from_step == 2
    assert resumed.completed_steps == 6
    assert resumed.compute_usage.train_steps == 4

