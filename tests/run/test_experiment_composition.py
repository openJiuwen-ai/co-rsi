# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Composed selectors freeze a complete, validated V1 execution configuration."""

import hashlib
import json
import shutil
from copy import deepcopy

import pytest
import yaml

from corsi.run.experiment import ExperimentError
from corsi.run.experiment import load_legacy_experiment as load_experiment
from corsi.run.experiment_composition import (
    composition_sha,
    raw_composition,
    validate_action,
    verify_frozen,
)
from tests.support.paths import PROJECT

pytestmark = pytest.mark.unit
EXPERIMENTS = PROJECT / "experiments"


@pytest.fixture
def assets(tmp_path):
    root = tmp_path / "experiments"
    comparison = PROJECT / "tests/fixtures/experiment-composition"
    for folder in ("datasets", "methods"):
        shutil.copytree(comparison / folder, root / folder)
    agents = EXPERIMENTS.parent / "src/corsi/agents"
    local = root / "_base"
    local.mkdir()
    for backend in ("miniagent", "jiuwenswarm"):
        (root / backend).mkdir()
        shutil.copy(agents / backend / f"components-{backend}.yaml", local)
        source = "miniagent-runtime.yaml" if backend == "miniagent" else "jiuwenswarm.yaml"
        shutil.copy(agents / backend / source, local / f"{backend}.yaml")
    return root


def select(
    root,
    *,
    backend="miniagent",
    name="searchqa",
    method="component",
    source="local",
    mode="evolution",
    **extra,
):
    if name != "searchqa":
        source = "local"
    folder = root / backend
    value = dict(
        schema_version=2,
        name=backend + "-" + name,
        harness="../_base/" + backend + ".yaml",
        dataset="../datasets/" + source + "/" + name + ".yaml",
        method="../methods/" + method + ".yaml",
        mode=mode,
        **extra,
    )
    path = folder / "selected.yaml"
    path.write_text(yaml.safe_dump(value, sort_keys=False), encoding="utf-8")
    return path


def update(path, edit):
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    edit(value)
    path.write_text(yaml.safe_dump(value, sort_keys=False), encoding="utf-8")


@pytest.mark.parametrize("backend", ["miniagent", "jiuwenswarm"])
@pytest.mark.parametrize("method", ["component", "gepa", "ace", "opro", "ahe"])
def test_method_is_shared_by_data_modes_and_counts_are_derived(assets, backend, method):
    fixed = load_experiment(select(assets, backend=backend, method=method))
    sampled = load_experiment(select(assets, backend=backend, method=method, source="sampled"))
    left, right = fixed["config"], sampled["config"]
    assert fixed["schema_version"] == sampled["schema_version"] == 2
    assert left["schema_version"] == right["schema_version"] == 1
    assert left["evolution"] == right["evolution"]
    assert left["agent"] == right["agent"]
    assert (
        fixed["composition"]["references"]["method"]
        == sampled["composition"]["references"]["method"]
    )
    assert left["benchmark"]["source"] == "local"
    assert right["benchmark"]["source"] == "skillopt2000"
    assert "options" not in right["benchmark"]
    if method == "component":
        assert left["training"]["batch_size"] == right["training"]["batch_size"] == 20
        assert (left["loop"]["max_attempts"], right["loop"]["max_attempts"]) == (1, 2)
    elif method == "gepa":
        assert left["loop"]["max_attempts"] < right["loop"]["max_attempts"]
    elif method == "ace":
        assert left["loop"]["max_attempts"] < right["loop"]["max_attempts"]
    if backend == "jiuwenswarm":
        assert left["benchmark"]["scoring"] == "text_em_f1"
        assert right["benchmark"]["scoring"] == "skillopt_hard_f1"
    assert left["evaluation"]["total_timeout"] < right["evaluation"]["total_timeout"]


@pytest.mark.parametrize("method", ["component", "gepa", "ace", "opro", "ahe"])
@pytest.mark.parametrize("source", ["local", "sampled"])
@pytest.mark.parametrize("name", ["searchqa", "hotpotqa"])
def test_both_harnesses_use_the_complete_shared_algorithm_parameters(assets, method, source, name):
    definition = yaml.safe_load(
        (assets / "methods" / (method + ".yaml")).read_text(encoding="utf-8")
    )
    assert "harnesses" not in definition
    configs = [
        load_experiment(select(assets, backend=backend, name=name, method=method, source=source))[
            "config"
        ]
        for backend in ("miniagent", "jiuwenswarm")
    ]
    assert configs[0]["training"] == configs[1]["training"] == definition["training"]
    parameters = []
    for config in configs:
        parameters.append(
            {
                key: deepcopy(config["evolution"][key])
                for key in ("strategy", "search", "edit_budget", "max_evidence_chars")
                if key in config["evolution"]
            }
        )
    assert parameters[0] == parameters[1]
    for key, value in definition["evolution"].items():
        if key == "search" and method != "opro":
            assert configs[0]["orchestrator"]["config"] == configs[1]["orchestrator"]["config"]
            assert all(
                configs[0]["orchestrator"]["config"][option] == setting
                for option, setting in value.items()
            )
        else:
            assert parameters[0][key] == value
    # Public Task budgets align; native Worker and resource boundaries stay
    # specific to each Harness.
    assert (
        configs[1]["agent"]["target"]["max_tokens"] == configs[0]["agent"]["target"]["max_tokens"]
    )
    assert configs[1]["evolution"]["editable_components"] == (
        ["prompt", "skill", "config"] if method in ("component", "ahe") else ["prompt"]
    )
    assert "type" not in configs[1]["agent"]["worker"]
    if method == "ahe":
        assert parameters[0]["edit_budget"] is None
        assert configs[1]["evolution"]["modules"] == dict(
            instructions=["prompts/**", "skills/**"], resource_selection=["agent.yaml"]
        )


@pytest.mark.parametrize(
    "method,tokens", [("gepa", 32768), ("ace", 16384), ("opro", 16384), ("ahe", 16384)]
)
def test_baseline_uses_selected_task_resources_and_evaluation_without_search(
    assets, method, tokens
):
    candidate = load_experiment(select(assets, method=method))
    baseline = load_experiment(select(assets, method=method, mode="baseline"))
    a, b = baseline["config"], candidate["config"]
    assert a["agent"]["target"]["max_tokens"] == tokens
    assert {k: v for k, v in a["agent"].items() if k != "worker"} == {
        k: v for k, v in b["agent"].items() if k != "worker"
    }
    assert a["evaluation"] == b["evaluation"] and a["benchmark"] == b["benchmark"]
    assert a["system_prompt"] == b["system_prompt"]
    assert a["loop"]["max_attempts"] == 0 and a["training"] is None
    assert a["evolution"]["strategy"] == "component_rca"
    assert a["orchestrator"] == dict(use="evaluation", config={}, operators={})
    assert a["agent"]["worker"].get("type") is None
    assert baseline["composition"]["method_id"] == method


def test_same_baseline_skeleton_retains_its_selected_method_identity(assets):
    ace = load_experiment(select(assets, method="ace", mode="baseline"))
    opro = load_experiment(select(assets, method="opro", mode="baseline"))
    assert ace["config"] == opro["config"]
    assert ace["sha256"] != opro["sha256"]
    assert ace["sha256"] == composition_sha(ace["config"], ace["composition"])


def test_invalid_search_override_cannot_hide_behind_baseline_mode(assets):
    path = select(
        assets,
        method="gepa",
        mode="baseline",
        overrides=dict(evolution=dict(search=dict(unknown_parameter=1))),
    )
    with pytest.raises(ValueError):
        load_experiment(path)


@pytest.mark.parametrize(
    "method,resources",
    [("gepa", ["prompt"]), ("ahe", ["prompt", "skill", "tool", "code", "config"])],
)
def test_transfer_preserves_budget_and_method_scope_but_uses_zero_search(assets, method, resources):
    resolved = load_experiment(
        select(
            assets, name="nq", method=method, mode="transfer", transfer_from="not-yet-mounted/run"
        )
    )
    config = resolved["config"]
    assert config["loop"]["max_attempts"] == 0 and config["training"] is None
    assert config["benchmark"]["counts"] == dict(train=2, val=2, test=2)
    assert config["transfer_resources"] == resources
    assert config["agent"]["target"]["max_tokens"] == (32768 if method == "gepa" else 16384)
    assert validate_action(resolved, "evaluate") and validate_action(resolved, "prepare")
    with pytest.raises(ExperimentError, match="requires corsi evaluate"):
        validate_action(resolved, "run")


@pytest.mark.parametrize(
    "variants",
    [
        {},
        {"jiuwenswarm": {"evolution": {"search": {"batch_size": 8}}}},
        {"jiuwenswarm": {"evolution": {"edit_budget": 4}}},
    ],
)
def test_method_cannot_reintroduce_harness_specific_algorithm_variants(assets, variants):
    path = select(assets, method="ace")
    method = assets / "methods/ace.yaml"
    update(method, lambda value: value.update(harnesses=variants))
    with pytest.raises(ExperimentError, match="Unknown|harnesses"):
        load_experiment(path)


@pytest.mark.parametrize("backend", ["miniagent", "jiuwenswarm"])
def test_harness_method_adapters_do_not_redefine_shared_algorithm_parameters(assets, backend):
    harness = yaml.safe_load((assets / "_base" / (backend + ".yaml")).read_text(encoding="utf-8"))
    for patch in harness["methods"].values():
        assert not {"training", "search", "edit_budget", "max_evidence_chars"} & patch.keys()
        assert (
            not {"strategy", "search", "edit_budget", "max_evidence_chars"}
            & patch.get("evolution", {}).keys()
        )


@pytest.mark.parametrize(
    "case",
    [
        "data_worker",
        "method_data",
        "harness_search",
        "benchmark_surface",
        "unknown_mode",
        "fixed_counts",
        "entry_source",
        "transfer_fields",
        "fragment_extends",
        "cycle",
        "credentials",
    ],
)
def test_invalid_composition_is_rejected_before_any_outputs(assets, case):
    path = select(assets)
    if case == "data_worker":
        update(
            assets / "datasets/local/searchqa.yaml",
            lambda value: value.update(agent=dict(worker={})),
        )
    elif case == "method_data":
        update(assets / "methods/component.yaml", lambda value: value.update(benchmark={}))
    elif case == "harness_search":
        update(
            assets / "_base/miniagent.yaml",
            lambda value: value["methods"]["component"].update(evolution=dict(search={})),
        )
    elif case == "benchmark_surface":
        update(
            assets / "_base/miniagent.yaml",
            lambda value: value["benchmarks"].update(searchqa=dict(agent=dict(components={}))),
        )
    elif case == "unknown_mode":
        update(path, lambda value: value.update(mode="unknown"))
    elif case == "fixed_counts":
        update(
            path,
            lambda value: value.update(
                overrides=dict(benchmark=dict(counts=dict(train=0, gate=16, sealed=32)))
            ),
        )
    elif case == "entry_source":
        update(
            path, lambda value: value.update(overrides=dict(benchmark=dict(source="skillopt2000")))
        )
    elif case == "transfer_fields":
        update(path, lambda value: value.update(transfer_from="source/run"))
    elif case == "fragment_extends":
        update(assets / "methods/component.yaml", lambda value: value.update(extends="other.yaml"))
    elif case == "cycle":
        update(path, lambda value: value.update(method=path.name))
    else:
        update(
            path,
            lambda value: value.update(
                overrides=dict(agent=dict(target=dict(api_key="literal-key")))
            ),
        )
    with pytest.raises(ValueError):
        load_experiment(path)
    assert not (assets / "output").exists()


@pytest.mark.parametrize(
    "field,value", [("search", {}), ("edit_budget", 6), ("max_evidence_chars", 120000)]
)
def test_harness_baseline_cannot_reintroduce_algorithm_parameters(assets, field, value):
    path = select(assets, mode="baseline")
    update(
        assets / "_base/miniagent.yaml",
        lambda runtime: runtime["config"]["evolution"].update({field: value}),
    )
    with pytest.raises(
        ExperimentError, match="baseline skeleton cannot define algorithm parameters"
    ):
        load_experiment(path)


def test_frozen_v2_survives_deleted_references_and_rejects_metadata_tampering(assets, tmp_path):
    resolved = load_experiment(select(assets, method="gepa", mode="baseline"))
    frozen = tmp_path / "frozen.yaml"
    frozen.write_text(yaml.safe_dump(resolved["config"]), encoding="utf-8")
    # Frozen counts and references can be loaded after the originals move.
    shutil.rmtree(assets)
    flat = load_experiment(frozen)
    assert flat["schema_version"] == 1 and flat["config"] == resolved["config"]
    assert verify_frozen(resolved, flat["config"])
    for field, value in (
        ("mode", "transfer"),
        ("method_id", "ace"),
        ("harness_backend", "jiuwenswarm"),
    ):
        broken = deepcopy(resolved)
        broken["composition"][field] = value
        with pytest.raises(ValueError):
            verify_frozen(broken, flat["config"])
    broken = deepcopy(resolved)
    broken["config"]["agent"]["target"]["max_tokens"] = 1
    with pytest.raises(ValueError):
        verify_frozen(broken, flat["config"])


def test_raw_composition_is_internal_complete_v1_for_fixture_overrides(assets, tmp_path):
    selected = raw_composition(select(assets, method="gepa", source="sampled"))
    assert selected["config"]["schema_version"] == 1
    assert "diagnose" not in selected["config"]["orchestrator"].get("operators", {})
    path = tmp_path / "flat.yaml"
    path.write_text(yaml.safe_dump(selected["config"]), encoding="utf-8")
    assert load_experiment(path)["config"]["loop"]["max_attempts"] == 11


def test_v1_hash_and_zero_attempt_run_acceptance_are_not_v2_mode_constraints():
    path = PROJECT / "tests/fixtures/legacy-config/searchqa-smoke.yaml"
    resolved = load_experiment(path)
    assert resolved["schema_version"] == 1 and "composition" not in resolved
    expected = hashlib.sha256(
        json.dumps(resolved["config"], sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    ).hexdigest()
    assert resolved["sha256"] == expected and verify_frozen(resolved, resolved["config"])
    assert validate_action(resolved, "run") and validate_action(resolved, "evaluate")


def test_ahe_auto_stage_timeout_uses_selected_recipe_and_keeps_explicit_timeout(assets):
    from corsi.run.native_methods import method_recipe

    method = assets / "methods/ahe.yaml"
    update(
        method,
        lambda value: (
            value.update(recipe="ahe-recipe.yaml"),
            value.pop("orchestrator", None),
        ),
    )
    path = assets / "methods/ahe-recipe.yaml"
    recipe = method_recipe("ahe")
    recipe["loop"].pop("stage_timeout")

    def load(limit):
        recipe["orchestrator"]["config"]["debugger_max_tasks"] = limit
        path.write_text(yaml.safe_dump(recipe))
        return load_experiment(select(assets, method="ahe", source="sampled"))["config"]

    small, large = load(10), load(40)
    assert small["orchestrator"]["config"]["debugger_max_tasks"] == 10
    assert large["orchestrator"]["config"]["debugger_max_tasks"] == 40
    assert large["loop"]["stage_timeout"] > small["loop"]["stage_timeout"]
    recipe["loop"]["stage_timeout"] = 123
    assert load(60)["loop"]["stage_timeout"] == 123
