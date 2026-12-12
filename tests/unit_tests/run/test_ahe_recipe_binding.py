# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""AHE editor and Filter bindings shared by planning and Recipe preparation."""

from functools import partial

import pytest

from corsi.run.experiment import load_legacy_experiment as load_experiment
from corsi.run.native_methods import preflight
from tests.unit_tests.run.experiment_configurations import write_config as _write_config

write_config = partial(_write_config, legacy=True)


def test_explicit_ahe_recipe_preserves_workswarm_and_configured_command(tmp_path):
    import yaml

    from corsi.run.native_methods import method_recipe

    recipe = tmp_path / "ahe.yaml"
    recipe.write_text(yaml.safe_dump(method_recipe("ahe")))
    config = tmp_path / "experiment.yaml"

    implicit = load_experiment(write_config(config, method="ahe"))["config"]
    assert implicit["orchestrator"]["operators"]["optimize"]["name"] == "AHELiteAgentMutator"

    explicit = load_experiment(write_config(config, method="ahe", overrides=dict(recipe=str(recipe))))["config"]
    optimize = explicit["orchestrator"]["operators"]["optimize"]
    assert optimize["name"] == "AHEAgenticMutator"
    assert optimize["config"]["agent"] == {"backend": "workswarm"}
    assert optimize["config"]["timeout"] == 1200

    agent = dict(backend="workswarm", args=["--custom"], model="editor-model")
    override = dict(operators=dict(optimize=dict(config=dict(agent=agent, timeout=45))))
    configured = load_experiment(
        write_config(config, method="ahe", overrides=dict(recipe=str(recipe), orchestrator=override))
    )["config"]["orchestrator"]["operators"]["optimize"]
    assert configured["config"]["agent"] == agent
    assert configured["config"]["timeout"] == 45


def test_ahe_dependency_missing_and_baseline_needs_no_agent(monkeypatch, tmp_path):
    config = load_experiment(write_config(tmp_path / "ahe.yaml", method="ahe"))["config"]
    monkeypatch.setattr("shutil.which", lambda _: None)
    preflight(config)  # The built-in editor needs no external executable.
    config = load_experiment(
        write_config(
            tmp_path / "external.yaml",
            method="ahe",
            overrides=dict(
                orchestrator=dict(
                    operators=dict(
                        optimize=dict(
                            use="ahe_agentic_mutator",
                            config=dict(agent=dict(backend="workswarm", command="missing-editor"), timeout=40),
                        )
                    )
                ),
            ),
        )
    )["config"]
    assert config["orchestrator"]["operators"]["optimize"]["name"] == "AHEAgenticMutator"
    with pytest.raises(ValueError, match="external Agent executable unavailable"):
        preflight(config)
    config["loop"]["max_attempts"] = 0
    preflight(config)


@pytest.mark.usefixtures("local_component_checks")
@pytest.mark.parametrize(
    "recipe_filter,schema,bad_field",
    [
        ("resource_guard", 2, None),
        ("resource_guard", 2, "metering"),
    ],
)
def test_explicit_ahe_filter_adapts_after_selection(tmp_path, schema, recipe_filter, bad_field, recipe_config):
    import sys

    import yaml

    from corsi.kernel.recipe import RecipeError, normalize_recipe
    from corsi.run.experiment import plan_experiment
    from corsi.run.experiment_scope import query_experiment_scope
    from corsi.run.native_methods import method_recipe
    from tests.unit_tests.run.experiment_configurations import entry

    recipe = method_recipe("ahe")
    recipe["orchestrator"]["operators"]["rollout"]["metering"] = "none"
    recipe["orchestrator"]["operators"]["diagnose"]["metering"] = "gateway"
    recipe_config["orchestrator"] = recipe["orchestrator"]
    direct = normalize_recipe(recipe_config, base_dir=tmp_path, components=False).config
    assert direct["orchestrator"]["operators"]["rollout"]["metering"] == "none"
    # An option belonging to the replaced ResourceGuard must not leak into the new Filter.
    recipe["orchestrator"]["operators"]["filter"] = dict(
        use=recipe_filter,
        **({"config": {"required_entries": {"outside.py": True}}} if recipe_filter == "resource_guard" else {}),
    )
    (tmp_path / "ahe.yaml").write_text(yaml.safe_dump(recipe))
    path = tmp_path / "experiment.yaml"
    config = {"python_version": list(sys.version_info[:2])}
    selected_binding = {
        "use": "ahe_manifest_filter",
        "metering": "external",
        "confg" if bad_field == "confg" else "config": config,
    }
    if bad_field == "metering":
        selected_binding["metering"] = "invalid"
    override = {"orchestrator": {"operators": {"filter": selected_binding}}}
    if schema == 1:
        write_config(path, method="ahe", overrides=dict(override, recipe="ahe.yaml"))
    else:
        document = entry(method="ahe")
        from pathlib import Path

        fragment = yaml.safe_load(Path(document["method"]).read_text())
        (tmp_path / "method.yaml").write_text(yaml.safe_dump(dict(fragment, recipe="ahe.yaml")))
        path.write_text(yaml.safe_dump(dict(document, method="method.yaml", overrides=override)))
    if bad_field:
        reason = "Unknown field" if bad_field == "confg" else "Expected gateway, external or none"
        issue = dict(path=f"orchestrator.operators.filter.{bad_field}", reason=reason)
        recipe_config["orchestrator"]["operators"]["filter"] = selected_binding
        with pytest.raises(RecipeError) as direct_error:
            normalize_recipe(recipe_config, base_dir=tmp_path, components=False)
        assert issue in direct_error.value.errors
        with pytest.raises(ValueError) as experiment_error:
            load_experiment(path)
        assert str(experiment_error.value) == f"{issue['path']}: {issue['reason']}"
        return
    effective = load_experiment(path)["config"]
    selected = effective["orchestrator"]["operators"]["filter"]
    assert selected["name"] == "AHEManifestFilter"
    assert selected["config"]["python_version"] == config["python_version"]
    assert query_experiment_scope(effective, {})["selection"]["operators"]["filter"] == selected
    from tests.unit_tests.run.experiment_fixture_materialization import write_fixture

    migrated = tmp_path / "single.yaml"
    write_fixture(path, migrated)
    plan = plan_experiment(migrated, tmp_path / "planned")
    frozen = normalize_recipe(plan["recipe"], base_dir=plan["base_dir"]).config["orchestrator"]["operators"]
    assert frozen["filter"]["name"] == "AHEManifestFilter"
    assert frozen["filter"]["config"]["python_version"] == config["python_version"]
    assert frozen["filter"]["metering"] == "external"
    for stage in ("rollout", "diagnose"):
        assert frozen[stage]["metering"] == direct["orchestrator"]["operators"][stage]["metering"]
    assert frozen["gate"]["name"] == "AHEAttributionGate"
