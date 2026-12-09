# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Verify the public AIME profiles and operation-specific bindings."""

import pytest

from corsi.run.experiment import load_experiment, plan_experiment


@pytest.mark.parametrize("backend", ["liteagent", "jiuwenswarm"])
def test_builtin_aime_uses_the_same_dataset_for_baseline_and_evolution(backend, tmp_path):
    path = f"builtin:aime/{backend}.yaml"
    resolved = load_experiment(path)
    config = resolved["config"]
    assert config["agent"]["backend"] == backend
    assert config["mode"] == "evolution"
    assert config["training"] == {"num_epochs": 1, "batch_size": 20}
    assert config["loop"]["max_attempts"] == 2
    worker = resolved["roles"]["worker"]
    assert worker["execution"] == ("process" if backend == "jiuwenswarm" else "container")
    expected = {
        "counts": {"train": 30, "val": 10, "test": 20},
        "seed": 42,
        "prompt_protocol": "flashrsi-v1",
    }
    assert config["benchmark"] == {"use": "aime", "config": expected}
    baseline = plan_experiment(path, tmp_path / "input", operation="evaluate")
    assert baseline["profile"]["dataset_plan"]["options"] == expected
    assert baseline["recipe"]["worker"] is None
