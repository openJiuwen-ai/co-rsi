# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Example Recipe configuration and component bindings."""

import os
from pathlib import Path

import pytest

from examples.cannbench_operator.cannbench_product import build_recipe, prepare_seed
from tests.unit_tests.examples.cannbench_operator.knowledge_files import resources
from tests.unit_tests.adapters.benchmarks.cannbench.product_inputs import inputs, make_dataset

pytestmark = [
    pytest.mark.skipif(os.name != "posix", reason="Component validation requires POSIX"),
    pytest.mark.usefixtures("local_component_checks"),
]


@pytest.mark.skipif(os.name != "posix", reason="Component validation requires POSIX")
def test_formal_task_uses_only_generic_operators(tmp_path):
    dataset, source, _ = inputs(tmp_path)
    bundle = resources(tmp_path / "bundle")
    seed = prepare_seed(
        source, tmp_path / "seed", dataset_root=dataset, operator="level1/exp", knowledge_dir=bundle
    )
    config = build_recipe(dataset, seed, operator="level1/exp", agent_uid=10001,
        evaluation=dict(command="unused", timeout=10)).config
    stages = config["orchestrator"]["operators"]
    assert stages["diagnose"]["name"] == "ArtifactAgentDiagnoser"
    assert stages["optimize"]["name"] == "ArtifactAgent"
    assert stages["filter"]["name"] == "TaskFunctionFilter"
    assert stages["gate"]["name"] == "TaskFunctionGate"
    assert stages["gate"]["config"]["function"]["module"] == "examples.cannbench_operator.gate"
    assert stages["gate"]["config"]["parameters"] == {"min_relative_gain": 0.015}
    assert config["evaluation"]["benchmark"]["config"]["profiling"]["enabled"] is True
    assert stages["diagnose"]["config"]["benchmark_tools"] == ["profile"]
    assert stages["optimize"]["config"]["benchmark_tools"] == ["profile", "compare_sources"]
    assert stages["filter"]["config"]["parameters"] == {"validation": "ablation"}
    assert all(
        stages[stage]["config"].get("session_service") is None for stage in ("diagnose", "optimize")
    )
    assert all(".cannbench" not in ref["module"] for ref in stages.values())


def test_official_mode_requires_an_evaluation_command(tmp_path):
    from examples.cannbench_operator.cannbench import build_recipe

    dataset = make_dataset(tmp_path / "data")
    with pytest.raises(ValueError):
        build_recipe(
            dataset,
            Path("examples/cannbench_operator/seed"),
            mode="stub",
            grading_mode="official",
        )
    recipe = build_recipe(
        dataset,
        Path("examples/cannbench_operator/seed"),
        mode="stub",
        grading_mode="official",
        levels=[1],
        train=0,
        gate=1,
        eval_command="bash scripts/run_evaluation.sh --source-dir {project} "
        "--task-dir {task_dir} --operator {operator} --device-id {device} "
        "--reports-dir {reports}",
        eval_cwd="/opt/cann-bench",
        eval_device="0",
    )
    config = recipe.config
    assert config["evaluation"]["benchmark"]["config"]["mode"] == "official"
    grading = config["evaluation"]["benchmark"]["config"]["eval"]
    assert grading["device"] == "0" and grading["cwd"] == "/opt/cann-bench"
    assert config["scope"]["editable"] == ["brief.md"]
    assert config["target"]["include"] == ["brief.md"]


def test_agent_mode_requires_the_outer_script_checkout(tmp_path):
    from examples.cannbench_operator.cannbench import build_recipe

    dataset = make_dataset(tmp_path / "data")
    with pytest.raises(ValueError):
        build_recipe(dataset, Path("examples/cannbench_operator/seed"), mode="agent")
