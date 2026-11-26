# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Data and method selection share matching baseline Task conditions."""

import pytest
import yaml

from tests.support.experiment_fixture_builder import write_fixture
from corsi.run.experiment import builtin_experiment, load_experiment, plan_experiment
from tests.support.paths import PROJECT

ROOT = PROJECT / "experiments"


def test_official_searchqa_baseline_resolves_without_evolution(tmp_path):
    canonical = builtin_experiment("searchqa")
    assert canonical == ROOT.parent / "examples/searchqa_harness/searchqa.yaml"
    path = "builtin:searchqa/baseline.yaml"
    baseline = load_experiment(path)["config"]
    evolution = load_experiment("builtin:searchqa/evolution.yaml")["config"]
    assert load_experiment(canonical)["config"] == evolution
    assert load_experiment(canonical.with_name("baseline.yaml"))["config"] == baseline
    assert load_experiment(canonical.with_name("evolution.yaml"))["config"] == evolution
    assert baseline["loop"]["max_attempts"] == 0
    plan = plan_experiment(path, tmp_path / "input")
    assert plan["recipe"]["orchestrator"]["use"] == "evaluation"
    assert plan["recipe"]["loop"]["max_attempts"] == 0
    assert baseline["benchmark"] == evolution["benchmark"]
    assert baseline["agent"]["target"] == evolution["agent"]["target"]
    with pytest.raises(ValueError, match="Unknown official configuration"):
        builtin_experiment("hotpotqa")


def test_default_compose_evaluates_the_official_evolution_source(tmp_path):
    compose = yaml.safe_load((PROJECT / "compose.yaml").read_text())
    command = compose["services"]["corsi"]["command"]
    assert command[:3] == ["evaluate", "--config", "builtin:searchqa/searchqa.yaml"]
    initial = plan_experiment(command[2], tmp_path / "initial", operation=command[0])
    legacy = plan_experiment(
        "builtin:searchqa/baseline.yaml", tmp_path / "legacy", operation="evaluate"
    )
    assert initial["resolved"]["config"]["loop"]["max_attempts"] > 0
    assert initial["data_plan"] == legacy["data_plan"]
    assert initial["profile"]["system_prompt"] == legacy["profile"]["system_prompt"]
    assert initial["recipe"] == dict(legacy["recipe"], name="searchqa-evolution")
    for backend in ("codex", "dsh", "pi", "claude"):
        args = compose["services"][f"corsi-{backend}"]["command"]
        assert args[:3] == ["evaluate", "--config", f"builtin:hello_world/{backend}.yaml"]
        plan = plan_experiment(args[2], tmp_path / backend, operation=args[0])
        assert plan["recipe"]["worker"] is None
        assert plan["resolved"]["config"]["benchmark"]["counts"] == dict(train=0, val=0, test=1)
        assert [item["field"] for item in plan["generated_resources"]] == ["target.source"]


@pytest.mark.parametrize("name,attempts", [("baseline", 0), ("evolution", 4)])
@pytest.mark.parametrize("builtin", [True, False])
def test_legacy_searchqa_extends_preserves_parent_mode(tmp_path, name, attempts, builtin):
    old = tmp_path / "old.yaml"
    parent = (
        f"builtin:searchqa/{name}.yaml" if builtin
        else str(PROJECT / "examples/searchqa_harness" / f"{name}.yaml")
    )
    old.write_text(
        f"extends: {parent}\nname: derived\nagent: {{target: {{max_tokens: 512}}}}\n"
    )
    canonical = tmp_path / "standalone.yaml"
    write_fixture(old, canonical)
    config = load_experiment(canonical)["config"]
    assert config["name"] == "derived"
    assert config["agent"]["target"]["max_tokens"] == 512
    assert config["loop"]["max_attempts"] == attempts
    assert config["training"] == (dict(num_epochs=1, batch_size=8) if attempts else None)
