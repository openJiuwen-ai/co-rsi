# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Experiment input declarations before preparation."""

import pytest
import yaml

from corsi.doctor import failed, input_resource_checks
from corsi.kernel.recipe import normalize_recipe
from corsi.run.experiment import plan_experiment


@pytest.mark.usefixtures("local_component_checks")
def test_experiment_plan_defers_only_generated_paths(tmp_path):
    plan = plan_experiment("builtin:searchqa/searchqa.yaml", tmp_path / "input", operation="evaluate")
    resolved = normalize_recipe(plan["recipe"], base_dir=plan["base_dir"])
    before = input_resource_checks(
        resolved.config, resolved.input_resources, generated=plan["generated_resources"]
    )
    assert not failed(before)
    benchmark = next(c for c in before if c["evidence"].get("component") == "evaluation.benchmark")
    assert benchmark["status"] == "skip"
    assert benchmark["evidence"]["deferred"] == ["evaluation.benchmark.config.manifest"]
    assert failed(input_resource_checks(resolved.config, resolved.input_resources))
    assert not (tmp_path / "input").exists()


def test_experiment_checks_real_temporary_outputs(tmp_path, monkeypatch):
    from corsi.doctor import PreflightError
    from corsi.kernel.recipe import ResolvedRecipe
    from corsi.run import experiment, harness

    final = tmp_path / "input"
    config = dict(name="test", agent=dict(backend="liteagent"), benchmark=dict(name="aime"))
    raw_recipe = dict(name="test")
    checked = ResolvedRecipe(
        dict(target=dict(source=str(final / "source"))),
        {},
        input_resources={
            "evaluation.benchmark": [
                dict(field="manifest", path=str(final / "dataset/manifest.json"), kind="file")
            ]
        },
    )
    plan = dict(
        resolved=dict(config=config),
        profile={},
        transfer=None,
        resource_transfer=False,
        prompt="",
        transferred=None,
        root_files=None,
        recipe=raw_recipe,
        base_dir=str(final),
        checked_recipe=checked,
    )

    def prepare(destination, **kwargs):
        destination.mkdir()
        (destination / "source").mkdir()
        (destination / "dataset").mkdir()
        path = destination / "recipe.yaml"
        path.write_text(yaml.safe_dump(raw_recipe))
        return path

    monkeypatch.setattr(harness, "prepare_profile", prepare)
    with pytest.raises(PreflightError, match="input.resources"):
        experiment.prepare_validated_experiment(plan, tmp_path / "staging")
    assert not final.exists()

    def complete(destination, **kwargs):
        path = prepare(destination, **kwargs)
        (destination / "dataset/manifest.json").write_text("{}")
        return path

    monkeypatch.setattr(harness, "prepare_profile", complete)
    assert experiment.prepare_validated_experiment(plan, tmp_path / "staging-complete").is_file()
    assert checked.input_resources["evaluation.benchmark"][0]["path"] == str(
        final / "dataset/manifest.json"
    )


def test_invalid_derived_recipe_leaves_no_experiment_tree(recipe_config, tmp_path, monkeypatch):
    from corsi.run import experiment
    from corsi.run.experiment_run import execute

    plan = dict(recipe=recipe_config, base_dir=str(tmp_path))
    plan["recipe"]["orchestrator"]["operators"].pop("gate")
    monkeypatch.setattr(experiment, "plan_experiment", lambda *args, **kwargs: plan)
    from corsi.kernel.recipe import RecipeError

    destination = tmp_path / "experiment"
    with pytest.raises(RecipeError):
        execute(destination, config=tmp_path / "unused.yaml", prepare_only=True)
    assert not destination.exists()
