# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Composed selectors freeze a complete, validated V1 execution configuration."""

import shutil
from copy import deepcopy
from pathlib import PurePosixPath

import pytest
import yaml

from corsi.run.experiment import ExperimentError
from corsi.run.experiment import load_legacy_experiment as load_experiment
from corsi.run.experiment_composition import validate_action
from tests.support.paths import PROJECT

pytestmark = pytest.mark.unit
EXPERIMENTS = PROJECT / "experiments"


@pytest.fixture
def assets(tmp_path):
    root = tmp_path / "experiments"
    comparison = PROJECT / "tests/fixtures/experiment-composition"
    for folder in ("datasets", "evolution-policies"):
        shutil.copytree(comparison / folder, root / folder)
    agents = PROJECT / "tests/fixtures/experiment-composition/harness"
    local = root / "_base"
    local.mkdir()
    for backend in ("liteagent", "jiuwenswarm"):
        (root / backend).mkdir()
        source = "liteagent-runtime.yaml" if backend == "liteagent" else "jiuwenswarm.yaml"
        shutil.copy(agents / source, local / f"{backend}.yaml")
    return root


def select(
    root,
    *,
    backend="liteagent",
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
        harness=PurePosixPath("..", "_base", f"{backend}.yaml").as_posix(),
        dataset=PurePosixPath("..", "datasets", source, f"{name}.yaml").as_posix(),
        method=PurePosixPath("..", "evolution-policies", f"{method}.yaml").as_posix(),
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


@pytest.mark.parametrize("method", ["gepa"])
def test_method_is_shared_by_data_modes_and_counts_are_derived(assets, method):
    backend = "jiuwenswarm"
    fixed = load_experiment(select(assets, backend=backend, method=method))
    sampled = load_experiment(select(assets, backend=backend, method=method, source="sampled"))
    left, right = fixed["config"], sampled["config"]
    assert fixed["schema_version"] == sampled["schema_version"] == 2
    assert left["schema_version"] == right["schema_version"] == 1
    assert left["evolution"] == right["evolution"]
    assert left["agent"] == right["agent"]
    assert fixed["composition"]["references"]["method"] == sampled["composition"]["references"]["method"]
    assert left["benchmark"]["config"]["source"] == "local"
    assert right["benchmark"]["config"]["source"] == "skillopt2000"
    assert "splits" not in right["benchmark"]["config"]
    if method == "component":
        assert left["training"]["batch_size"] == right["training"]["batch_size"] == 20
        assert (left["loop"]["max_attempts"], right["loop"]["max_attempts"]) == (1, 2)
    elif method == "gepa":
        assert left["loop"]["max_attempts"] < right["loop"]["max_attempts"]
    elif method == "ace":
        assert left["loop"]["max_attempts"] < right["loop"]["max_attempts"]
    assert left["benchmark"]["variant"] == "text-em-f1"
    assert right["benchmark"]["variant"] == "skillopt-hard-f1"
    assert left["evaluation"]["total_timeout"] < right["evaluation"]["total_timeout"]


@pytest.mark.parametrize("method", ["ahe"])
def test_harness_does_not_override_shared_parameters(assets, method):
    definition = yaml.safe_load((assets / "evolution-policies" / (method + ".yaml")).read_text(encoding="utf-8"))
    assert "harnesses" not in definition
    configs = [
        load_experiment(select(assets, backend=backend, method=method))["config"]
        for backend in ("liteagent", "jiuwenswarm")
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
        if key == "search":
            assert configs[0]["orchestrator"]["config"] == configs[1]["orchestrator"]["config"]
            assert all(configs[0]["orchestrator"]["config"][option] == setting for option, setting in value.items())
        else:
            assert parameters[0][key] == value
    # Public Task budgets align; native Worker and resource boundaries stay
    # specific to each Harness.
    assert configs[1]["agent"]["target"]["max_tokens"] == configs[0]["agent"]["target"]["max_tokens"]
    assert configs[1]["evolution"]["editable_components"] == (
        ["prompt", "skill", "config"] if method == "ahe" else ["prompt"]
    )
    assert "type" not in configs[1]["agent"]["worker"]
    if method == "ahe":
        assert parameters[0]["edit_budget"] is None
        assert configs[1]["evolution"]["modules"] == dict(
            instructions=["prompts/**", "skills/**"], resource_selection=["agent.yaml"]
        )


@pytest.mark.parametrize("method,tokens", [("gepa", 32768)])
def test_baseline_uses_selected_task_resources_and_evaluation_without_search(assets, method, tokens):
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
    [("ahe", ["prompt", "skill", "tool", "code", "config"])],
)
def test_transfer_preserves_budget_and_method_scope_but_uses_zero_search(assets, method, resources):
    path = select(assets, name="nq", method=method, mode="transfer", transfer_from="not-yet-mounted/run")
    resolved = load_experiment(path)
    archived_path = path.parent / "not-yet-mounted/run"
    target_baseline = load_experiment(select(assets, name="nq", method=method, mode="baseline"))
    source = load_experiment(select(assets, method=method))
    config = resolved["config"]
    assert config["loop"]["max_attempts"] == 0 and config["training"] is None
    assert config["benchmark"] == target_baseline["config"]["benchmark"]
    assert config["evaluation"] == target_baseline["config"]["evaluation"]
    assert config["benchmark"]["config"]["counts"] == dict(train=2, val=2, test=2)
    assert config["transfer_resources"] == resources
    assert config["transfer_from"] == str(archived_path.resolve())
    assert config["agent"]["target"] == source["config"]["agent"]["target"]
    assert config["agent"]["target"]["max_tokens"] == (32768 if method == "gepa" else 16384)
    assert validate_action(resolved, "evaluate") and validate_action(resolved, "prepare")
    with pytest.raises(ExperimentError, match="requires corsi evaluate"):
        validate_action(resolved, "run")


@pytest.mark.parametrize("variants", [{"jiuwenswarm": {"evolution": {"search": {"batch_size": 8}}}}])
def test_method_cannot_reintroduce_harness_specific_algorithm_variants(assets, variants):
    path = select(assets, method="ace")
    method = assets / "evolution-policies/ace.yaml"
    update(method, lambda value: value.update(harnesses=variants))
    with pytest.raises(ExperimentError, match="Unknown|harnesses"):
        load_experiment(path)


def test_harness_method_adapters_do_not_redefine_shared_algorithm_parameters(assets):
    for backend in ("liteagent", "jiuwenswarm"):
        harness = yaml.safe_load((assets / "_base" / (backend + ".yaml")).read_text(encoding="utf-8"))
        for patch in harness["methods"].values():
            assert not {"training", "search", "edit_budget", "max_evidence_chars"} & patch.keys()
            assert not {"strategy", "search", "edit_budget", "max_evidence_chars"} & patch.get("evolution", {}).keys()


@pytest.mark.parametrize("case", ["data_worker", "credentials"])
def test_invalid_composition_is_rejected_before_any_outputs(assets, case):
    path = select(assets)
    if case == "data_worker":
        update(
            assets / "datasets/local/searchqa.yaml",
            lambda value: value.update(agent=dict(worker={})),
        )
    else:
        update(
            path,
            lambda value: value.update(overrides=dict(agent=dict(target=dict(api_key="literal-key")))),
        )
    with pytest.raises(ValueError):
        load_experiment(path)
    assert not (assets / "output").exists()


@pytest.mark.parametrize("field,value", [("search", {})])
def test_harness_baseline_cannot_reintroduce_algorithm_parameters(assets, field, value):
    path = select(assets, mode="baseline")
    update(
        assets / "_base/liteagent.yaml",
        lambda runtime: runtime["config"]["evolution"].update({field: value}),
    )
    with pytest.raises(ExperimentError, match="baseline skeleton cannot define algorithm parameters"):
        load_experiment(path)
