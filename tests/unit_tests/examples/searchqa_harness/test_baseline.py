# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""The official source selects the same Task conditions for both operations."""

import pytest
import yaml

from corsi.run.experiment import builtin_experiment, load_experiment, plan_experiment
from tests.support.paths import PROJECT


def test_official_searchqa_evaluation_keeps_evolution_task_conditions(tmp_path):
    path = "builtin:searchqa/searchqa.yaml"
    canonical = builtin_experiment("searchqa")
    assert canonical == PROJECT / "examples/searchqa_harness/searchqa.yaml"
    assert load_experiment(canonical) == load_experiment(path)
    baseline = plan_experiment(path, tmp_path / "baseline", operation="evaluate")
    evolution = plan_experiment(path, tmp_path / "evolution", operation="run")

    recipe = baseline["recipe"]
    assert recipe["orchestrator"]["use"] == "evaluation"
    assert recipe["worker"] is None
    assert recipe["loop"]["max_attempts"] == 0
    assert evolution["recipe"]["loop"]["max_attempts"] == 4
    assert recipe["loop"]["budget"] == evolution["recipe"]["loop"]["budget"]
    assert recipe["evaluation"] == evolution["recipe"]["evaluation"]
    assert recipe["target"] == evolution["recipe"]["target"]
    assert baseline["data_plan"] == evolution["data_plan"]
    assert baseline["profile"]["dataset_plan"]["options"]["counts"] == {
        "train": 32, "val": 16, "test": 32,
    }
    assert baseline["profile"]["dataset_plan"]["options"]["seed"] == 42

    with pytest.raises(ValueError, match="Unknown official configuration"):
        builtin_experiment("hotpotqa")


def test_retired_searchqa_names_no_longer_resolve():
    for name in ("baseline.yaml", "evolution.yaml"):
        with pytest.raises(ValueError, match="Unknown official configuration"):
            load_experiment(f"builtin:searchqa/{name}")
        with pytest.raises(ValueError, match="missing or unreadable"):
            load_experiment(PROJECT / "examples/searchqa_harness" / name)


def test_default_compose_evaluates_explicit_configurations(tmp_path):
    compose = yaml.safe_load((PROJECT / "compose.yaml").read_text())
    command = compose["services"]["corsi"]["command"]
    assert command[:3] == ["evaluate", "--config", "builtin:searchqa/searchqa.yaml"]
    for backend in ("codex", "dsh", "pi", "claude"):
        args = compose["services"][f"corsi-{backend}"]["command"]
        assert args[:3] == ["evaluate", "--config", f"builtin:hello_world/{backend}.yaml"]
        plan = plan_experiment(args[2], tmp_path / backend, operation=args[0])
        assert plan["recipe"]["worker"] is None
        assert plan["resolved"]["config"]["benchmark"]["config"]["counts"] == dict(
            train=0, val=0, test=1
        )
        assert [item["field"] for item in plan["generated_resources"]] == ["target.source"]
