from __future__ import annotations

import pytest

from corsi.substrate.metering.llm_meter import BudgetExhausted, CallContext, UsageMeter


def test_dual_track_gpu_compute_metering_and_budget_cap():
    facts = []
    meter = UsageMeter("run-gpu", facts.append, token_limit=1000, gpu_hours_limit=0.5)
    meter.record(
        "llm-1",
        CallContext("run-gpu", "worker_usage", "diagnose", attempt_id="attempt-0"),
        dict(input_tokens=100, output_tokens=50),
        provider="openai",
        model="gpt",
    )
    meter.record_training(
        "train-1",
        CallContext("run-gpu", "training_compute", "optimize", attempt_id="attempt-0"),
        dict(gpu_seconds=900.0, train_steps=50, peak_vram_mb=12400.0, device_count=1),
        provider="jev_trainer",
        model="jev-gen-1",
    )
    summary = meter.summary()
    assert summary["known_tokens"] == 150
    assert summary["incomplete_usage"] == 0
    assert summary["training_gpu_seconds"] == 900.0
    assert summary["training_gpu_hours"] == pytest.approx(0.25)
    assert summary["training_steps"] == 50
    assert summary["peak_vram_mb"] == 12400.0
    meter.check_budget()

    restored = UsageMeter("run-gpu", lambda _: None, token_limit=1000, gpu_hours_limit=0.5)
    restored.restore(facts)
    assert restored.summary() == summary

    meter.record_training(
        "train-2",
        CallContext("run-gpu", "training_compute", "optimize", attempt_id="attempt-1"),
        dict(gpu_seconds=1000.0, train_steps=60, peak_vram_mb=12800.0, device_count=1),
        provider="jev_trainer",
        model="jev-gen-2",
    )
    with pytest.raises(BudgetExhausted):
        meter.check_budget()

