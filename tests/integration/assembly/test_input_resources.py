# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Declared input preflight through real component workers and preparation."""

import pytest
import yaml

from corsi.doctor import diagnose, failed, input_resource_checks
from corsi.kernel.recipe import RecipeError, load_recipe
from tests.support.recipe import make_config


def recipe(tmp_path, name, config):
    value = make_config(tmp_path)
    value["target"]["adapter"] = dict(
        module="tests.support.resource_components", name=name, config=config
    )
    path = tmp_path / "recipe.yaml"
    path.write_text(yaml.safe_dump(value))
    return path


def target_checks(result):
    return [
        c
        for c in result["checks"]
        if c["id"] == "input.resources" and c["evidence"].get("component") == "target.adapter"
    ]


def test_labels_not_paths_and_absent_declaration_distinguished(tmp_path):
    path = recipe(tmp_path, "NoInputs", {})
    result = diagnose(recipe=path, components=True)
    assert not failed(result["checks"])
    assert target_checks(result)[0]["status"] == "pass"
    assert any(
        c["status"] == "skip" and c["evidence"].get("component") == "evaluation.benchmark"
        for c in result["checks"]
        if c["id"] == "input.resources"
    )


def test_declared_other_name_checked_and_paths_relative_to_recipe(tmp_path, monkeypatch):
    path = recipe(tmp_path, "DeclaredTarget", dict(dataset_path="input.json"))
    data = tmp_path / "input.json"
    data.write_text("{}")
    monkeypatch.chdir(tmp_path.parent)
    good = diagnose(recipe=path, components=True)
    assert target_checks(good)[0]["status"] == "pass"
    data.unlink()
    missing = target_checks(diagnose(recipe=path, components=True))[0]
    assert missing["status"] == "fail"
    assert missing["evidence"]["failures"] == [
        dict(
            field="target.adapter.config.dataset_path",
            kind="file",
            reason="Required input does not exist",
        )
    ]
    data.mkdir()
    wrong_type = target_checks(diagnose(recipe=path, components=True))[0]
    assert wrong_type["evidence"]["failures"][0]["reason"] == "Expected a regular file"


def test_invalid_declaration_is_configuration_error(tmp_path):
    path = recipe(tmp_path, "BadDeclaration", {})
    with pytest.raises(RecipeError, match=r"target.adapter.config.input_resources.0.path"):
        load_recipe(path)


def test_missing_declared_input_blocks_init_before_business_writes(tmp_path):
    from corsi.doctor import PreflightError
    from corsi.kernel.assembly import create_run

    path = recipe(tmp_path, "DeclaredTarget", dict(dataset_path="missing"))
    resolved = load_recipe(path, components=False)
    output = tmp_path / "run"
    with pytest.raises(PreflightError, match="input.resources"):
        with create_run(resolved, run_dir=output):
            pytest.fail("Missing resource reached assembly")
    assert not output.exists()


def test_default_does_not_claim_component_inputs_checked(tmp_path):
    path = recipe(tmp_path, "DeclaredTarget", dict(dataset_path="missing"))
    result = diagnose(recipe=path)
    assert not failed(result["checks"])
    assert any(
        c["id"] == "input.resources"
        and c["status"] == "skip"
        and "not been declared" in c["reason"]
        for c in result["checks"]
    )


def test_generated_exemption_exact_and_only_before_preparation(tmp_path):
    resource = dict(field="dataset", path=str(tmp_path / "future"), kind="file")
    resources = {"evaluation.benchmark": [resource]}
    generated = [dict(resource, field="evaluation.benchmark.config.dataset")]
    before = input_resource_checks({}, resources, generated=generated)
    assert before[0]["status"] == "skip" and not failed(before)
    assert failed(input_resource_checks({}, resources))
    assert failed(
        input_resource_checks({}, resources, generated=[dict(generated[0], field="other")])
    )
    (tmp_path / "future").write_text("{}")
    assert input_resource_checks({}, resources)[0]["status"] == "pass"
    assert input_resource_checks({}, resources, resume=True)[0]["status"] == "skip"


def test_directory_permissions_and_no_mutation(tmp_path, monkeypatch):
    import corsi.doctor as doctor

    resources = {"target.adapter": [dict(field="folder", path=str(tmp_path), kind="directory")]}
    monkeypatch.setattr(doctor.os, "access", lambda path, mode: False)
    result = input_resource_checks({}, resources)
    assert result[0]["status"] == "fail"
    assert (
        result[0]["evidence"]["failures"][0]["reason"]
        == "Required input is not readable or accessible"
    )
    assert list(tmp_path.iterdir()) == []


def test_experiment_checks_real_temporary_outputs(tmp_path, monkeypatch):
    from corsi.doctor import PreflightError
    from corsi.kernel.recipe import ResolvedRecipe
    from corsi.run import experiment, harness

    final = tmp_path / "input"
    config = dict(name="test", agent=dict(backend="miniagent"), benchmark=dict(name="aime"))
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


def test_cli_text_identifies_missing_field(tmp_path, capsys):
    from corsi.cli import main

    path = recipe(tmp_path, "DeclaredTarget", dict(dataset_path="missing"))
    assert main(["doctor", "--recipe", str(path), "--components"]) == 1
    output = capsys.readouterr().out
    assert "target.adapter.config.dataset_path: Required input does not exist" in output


def test_experiment_plan_defers_only_generated_paths(tmp_path):
    from corsi.kernel.recipe import normalize_recipe
    from corsi.run.experiment import plan_experiment

    plan = plan_experiment("builtin:searchqa/baseline.yaml", tmp_path / "input")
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


def test_native_backend_still_checks_its_declared_runtime_fields(tmp_path):
    from corsi.doctor import environment_checks

    config = dict(
        target=dict(
            adapter=dict(
                module="corsi.adapters.targets.harness.legacy",
                name="SnapshotHarness",
                config=dict(backend="miniagent", python_executable=str(tmp_path / "missing")),
            )
        )
    )
    result = next(c for c in environment_checks(config) if c["id"] == "agent.backend")
    assert result["status"] == "fail"
    assert "python_executable" in result["evidence"]["missing"]
