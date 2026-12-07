from __future__ import annotations

import sys
from pathlib import Path

import pytest


def test_run_smoke_mock_end_to_end(tmp_path: Path, monkeypatch):
    pytest.importorskip("torch")
    from experiments.model_harness_rsi.causal_verl_smoke.run_verl_e2e_smoke import run_smoke

    monkeypatch.setenv("CORSI_VERL_WORKER_MODE", "mock")
    summary = run_smoke(
        work_dir=tmp_path / "smoke",
        base_model="Qwen/Qwen3.5-4B",
        verl_python=sys.executable,
        backend="mock_causal_lm",
        max_steps=2,
        group_size=2,
    )
    assert summary["prefix_all_valid"] is True
    assert summary["decontamination_removed"] == 0
    assert summary["completed_steps"] == 2
    assert summary["output_model_ref"]["format"] == "peft_lora"
    assert summary["metrics"]["used_verl_dataproto"] == 1.0
    assert (tmp_path / "smoke" / "verl_e2e_smoke_summary.json").is_file()

