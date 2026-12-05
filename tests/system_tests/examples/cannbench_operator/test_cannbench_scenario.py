# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""CANNBench scenario wiring: prepare, init, run and report without NPU or model."""

import json
import os
from pathlib import Path

import pytest

from tests.unit_tests.adapters.benchmarks.cannbench.product_inputs import make_dataset

pytestmark = pytest.mark.skipif(
    os.name != "posix", reason="Formal execution requires the POSIX process owner"
)


@pytest.mark.usefixtures("local_component_checks")
def test_generated_stub_recipe_loads_and_baseline_is_idempotent(tmp_path, monkeypatch):
    import corsi.kernel.recipe as recipe_module
    from corsi.kernel.assembly import create_run, resume_run
    from corsi.kernel.registry import builtin_registry
    from examples.cannbench_operator.cannbench import build_recipe

    normalize = recipe_module.normalize_recipe
    registry = builtin_registry()

    def check_generated_bindings(config, **kwargs):
        for stage, binding in config["orchestrator"]["operators"].items():
            entry = registry.resolve(stage, binding["use"])
            assert entry.module.startswith("library.common.operators.")
        return normalize(config, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(recipe_module, "normalize_recipe", check_generated_bindings)
        dataset = make_dataset(tmp_path / "data")
        recipe = build_recipe(
            dataset,
            Path("examples/cannbench_operator/seed"),
            mode="stub",
            levels=[1],
            train=0,
            gate=2,
            test=1,
            max_attempts=0,
        )
    with create_run(recipe, run_dir=tmp_path / "run") as run:
        result = run.run()
        assert result["reason"] == "attempt_limit"
        assert result["selected_version"] == run.root_id
        root_id = run.root_id
        directory = run.directory
    with resume_run(tmp_path / "run") as run:
        assert run.run() == result

    archive = (directory / "archive.jsonl").read_text(encoding="utf-8")
    records = [json.loads(line) for line in archive.splitlines() if line.strip()]
    evaluations = [
        record["event"] for record in records if record["event"]["kind"] == "evaluation_recorded"
    ]
    assert [event["evaluation_id"] for event in evaluations] == ["baseline"]
    gate = evaluations[0]
    assert gate["snapshot"]["snapshot_id"] == root_id
    assert gate["purpose"] == "val"
    assert gate["conditions"]["grader_id"].startswith("cannbench:")
    assert gate["conditions"]["split"] == "val"
    assert gate["conditions"]["task_ids"] == ["level1/exp", "level1/swi_glu"]
    assert set(gate["metrics"]) == {"correct", "score"}
    assert gate["metrics"]["correct"] == 1.0
    bundles = [path for path in (directory / "target-outputs").glob("*.tar.gz")]
    assert len(bundles) == 2
