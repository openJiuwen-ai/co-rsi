# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Recipe adaptation only: no platform, model, verifier or experiment launch."""

import pytest

from examples.cannbench_operator.cannbench_product import build_recipe, prepare_seed
from tests.unit_tests.adapters.benchmarks.cannbench.product_inputs import inputs
from tests.unit_tests.examples.cannbench_operator.knowledge_files import resources


@pytest.mark.parametrize("flow", ["default", "tree_exploration"])
def test_cann_profile_assembly_and_legacy_compatibility(tmp_path, monkeypatch, flow):
    from corsi.kernel import recipe as recipes

    original = recipes.normalize_recipe
    monkeypatch.setattr(recipes, "normalize_recipe", lambda config, **kw: original(config, components=False, **kw))
    dataset, source, _ = inputs(tmp_path)
    bundle = resources(tmp_path / "bundle")
    seed = prepare_seed(
        source,
        tmp_path / "seed",
        dataset_root=dataset,
        operator="level1/exp",
        knowledge_dir=bundle,
        optimization_flow=flow,
    )
    config = build_recipe(
        dataset,
        seed,
        operator="level1/exp",
        evaluation={
            "command": "bash scripts/run_evaluation.sh --device-id {device}",
            "timeout": 30,
        },
        optimization_flow=flow,
    ).config
    stages = config["orchestrator"]["operators"]
    from corsi.kernel.registry import builtin_registry

    generic_modules = {entry.module for entry in builtin_registry().list(scope="generic")}
    assert all(binding["module"] in generic_modules for binding in stages.values())
    assert config["orchestrator"]["use"] == flow
    if flow == "tree_exploration":
        assert stages["select"]["name"] == "BatchFunctionSelector"
        assert stages["select"]["config"]["count"] == 4
        assert stages["diagnose"]["name"] == "JointArtifactAgentDiagnoser"
        assert stages["diagnose"]["config"]["benchmark_tools"] == []
        assert stages["optimize"]["config"]["benchmark_tools"] == [
            "profile",
            "compare_sources",
            "validate_public",
        ]
        assert stages["filter"]["config"]["parameters"] == {"validation": "public"}
        assert stages["gate"]["config"]["function"]["name"] == "admit_exploration"
        assert config["loop"]["concurrency"]["max_active_workers"] == 4
        assert config["evaluation"]["benchmark"]["config"]["eval"]["device_selection"]["policy"] == "least_busy"
        assert "ALL public cases" in (seed / "context/IMPLEMENT.md").read_text()
    else:
        assert stages["select"]["name"] == "GreedyBest"
        assert stages["optimize"]["config"]["benchmark_tools"] == ["profile", "compare_sources"]
        assert stages["filter"]["config"]["parameters"] == {"validation": "ablation"}
        assert stages["gate"]["config"]["function"]["name"] == "admit"


def test_cann_parallel_agent_selector_remains_explicitly_available(tmp_path, monkeypatch):
    from corsi.kernel import recipe as recipes

    original = recipes.normalize_recipe
    monkeypatch.setattr(recipes, "normalize_recipe", lambda config, **kw: original(config, components=False, **kw))
    dataset, source, _ = inputs(tmp_path)
    seed = prepare_seed(
        source,
        tmp_path / "seed",
        dataset_root=dataset,
        operator="level1/exp",
        knowledge_dir=resources(tmp_path / "kb"),
        optimization_flow="tree_exploration",
    )
    config = build_recipe(
        dataset,
        seed,
        operator="level1/exp",
        evaluation={"command": "unused", "timeout": 30},
        optimization_flow="tree_exploration",
        exploration_workers=6,
        operator_overrides={"select": "agent_tree_selector"},
    ).config
    binding = config["orchestrator"]["operators"]["select"]
    assert binding["name"] == "AgentTreeSelector"
    assert binding["config"]["count"] == 6
    assert binding["config"]["agent"]["backend"] == "workswarm"
