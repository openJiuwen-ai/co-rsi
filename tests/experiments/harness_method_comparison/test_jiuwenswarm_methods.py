# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Harness capability, actual Worker and frozen native configuration assembly."""

import pytest

from corsi.adapters.shared.native_options import normalize_native
from corsi.adapters.workers.client import AgentClient
from corsi.agents.registry import harness
from corsi.kernel.runtime import operator_class
from corsi.reports.reading import overview
from corsi.run.experiment import load_experiment, plan_experiment
from corsi.run.harness import target_configuration
from tests.support.experiment_configs import write_config
from tests.support.jiuwenswarm_methods_fixtures import _native
from tests.support.paths import PROJECT

ROOT = PROJECT / "experiments"


METHODS = {"gepa": "population", "ace": "ace", "opro": "batch", "ahe": "ahe"}


BENCHMARKS = ("aime", "searchqa", "hotpotqa", "nq", "triviaqa", "musique")


@pytest.mark.parametrize("name", BENCHMARKS)
@pytest.mark.parametrize("method,mode", METHODS.items())
def test_six_benchmarks_four_methods_plan_without_model_calls(
    name, method, mode, tmp_path, monkeypatch
):
    managed = _native(tmp_path, monkeypatch)
    path = tmp_path / "method.yaml"
    write_config(path, benchmark=name, method=method, harness="jiuwenswarm", dataset="sampled")
    destination = tmp_path / "not-created"
    plan = plan_experiment(path, destination)
    assert not destination.exists()
    config, recipe = plan["resolved"]["config"], plan["recipe"]
    baseline = load_experiment(
        write_config(
            tmp_path / "baseline.yaml",
            benchmark=name,
            mode="baseline",
            method=method,
            harness="jiuwenswarm",
            dataset="sampled",
        )
    )["config"]
    assert config["benchmark"] == baseline["benchmark"]
    assert config["agent"]["target"] == baseline["agent"]["target"]
    assert config["system_prompt"] == baseline["system_prompt"]
    assert recipe["orchestrator"]["use"] == mode
    operators = recipe["orchestrator"]["operators"]
    expected_filter = dict(
        gepa="gepa_minibatch_guard", ace="ace_playbook_guard", opro="syntax_check"
    )
    if method in expected_filter:
        assert operators["filter"]["use"] == expected_filter[method]
    expected = {
        "gepa": ("GEPAReflectionDiagnoser", "GEPAInstructionMutator"),
        "ace": ("ACEPlaybookReflector", "ACEPlaybookUpdater"),
        "opro": ("OPROHistoryDiagnoser", "OPROInstructionMutator"),
        "ahe": ("AHEDebugger", "AHEMiniAgentMutator"),
    }[method]
    for stage, class_name in zip(("diagnose", "optimize"), expected, strict=True):
        binding = operators[stage]
        assert binding["name"] == class_name
        operator_class(binding).normalize_config(binding["config"], base_dir=destination)
    if method == "opro":
        assert config["loop"]["max_attempts"] > 0 and "search" not in config["evolution"]
        assert operators["score"] == dict(use="full_train_batch_scorer")
        assert operators["gate"] == dict(
            module="library.operators.gate.agent_gate",
            name="AgentGate",
            config=dict(
                require_strict_improvement=True, minimum_retention=1.0, maximum_token_ratio=2.0
            ),
        )
    expected_paths = (
        ["agent.yaml", "prompts/**", "skills/**"] if method == "ahe" else ["prompts/system.md"]
    )
    assert recipe["scope"] == dict(
        editable=expected_paths, readonly=[], no_access=list(harness("jiuwenswarm").no_access)
    )
    target = recipe["target"]["adapter"]["config"]
    assert target["backend"] == "jiuwenswarm"
    assert target["container_image"] == "corsi-jiuwenswarm:latest"
    worker = recipe["worker"]["client"]
    if method == "ahe":
        assert "source_dir" not in target
        assert worker["name"] == "AgentClient" and worker["config"]["backend"] == "miniagent"
        assert not {"source_dir", "python_executable", "environment"} & worker["config"].keys()
        normalized = AgentClient.normalize_config(worker["config"], base_dir=destination)
        assert normalized["max_turns"] == 1 and normalized["edit_max_turns"] == 30
        assert normalized["max_calls"] == 30 and normalized["model_api"] == "chat_completions"
        assert normalized["reasoning_effort"] == "high" and normalized["llm_max_retries"] == 1
        label = "诊断／修改 Worker：miniagent"
    else:
        normalized = AgentClient.normalize_config(worker["config"], base_dir=destination)
        assert normalized["backend"] == "jiuwenswarm" and normalized["model_api"] == "auto"
        assert "container_image" not in normalized
        assert normalized["worker_execution"] == "process"
        assert normalized["source_dir"] == managed["source_dir"]
        assert normalized["python_executable"] == managed["python_executable"]
        assert normalized["max_turns"] == 1 and normalized["max_calls"] == 4
        label = "诊断／修改 Worker：jiuwenswarm"
    assert normalized["model_env"] == "WORKER_MODEL_NAME" and normalized["upstream_stream"]
    page = overview(config, {}, None, "prepared", [], None, None)
    assert "答题 Harness：jiuwenswarm" in page and label in page


@pytest.mark.parametrize("name", ("searchqa", "hotpotqa"))
@pytest.mark.parametrize("method", METHODS)
def test_published_method_templates_keep_the_generic_task(name, method, tmp_path):
    baseline = load_experiment(
        write_config(
            tmp_path / "baseline.yaml",
            benchmark=name,
            method=method,
            mode="baseline",
            harness="jiuwenswarm",
            dataset="sampled",
        )
    )["config"]
    config = load_experiment(
        write_config(
            tmp_path / "evolution.yaml",
            benchmark=name,
            method=method,
            harness="jiuwenswarm",
            dataset="sampled",
        )
    )["config"]
    assert config["agent"]["target"] == baseline["agent"]["target"]
    assert config["benchmark"] == baseline["benchmark"]
    assert config["evaluation"] == baseline["evaluation"]
    assert config["system_prompt"] == baseline["system_prompt"]


def test_published_component_and_transfer_load_current_operator_classes(tmp_path, monkeypatch):
    from corsi.agents.registry import resolve

    metadata = _native(tmp_path, monkeypatch)
    comparison = ROOT / "harness-method-comparison/jiuwenswarm-searchqa-component-prompt.yaml"
    transfer = write_config(
        tmp_path / "transfer.yaml", benchmark="nq", harness="jiuwenswarm", mode="baseline",
        overrides=dict(transfer_from=str(tmp_path / "source"), transfer_resources=["prompt", "skill", "config"]),
    )
    import yaml

    config = yaml.safe_load(transfer.read_text())
    config.update(mode="transfer", transfer_method="component")
    transfer.write_text(yaml.safe_dump(config))
    agent = load_experiment(transfer)["config"]["agent"]
    native = {key: metadata[key] for key in ("source_dir", "python_executable")}
    native["environment"] = agent["environment"]
    frozen_target = normalize_native(
        target_configuration(agent["backend"], native, agent["target"]), transfer.parent
    )

    def selected_resources(path, requested, *, expected_method):
        assert requested == ["prompt", "skill", "config"]
        assert expected_method == "component"
        return dict(target_adapter=dict(config=frozen_target)), {}, {}

    monkeypatch.setattr("corsi.run.resource_transfer.selected_resources", selected_resources)
    expected = {
        "diagnose": ("library.operators.diagnose.component_rca", "ComponentDiagnose"),
        "optimize": ("library.operators.optimize.component_rca", "ComponentOptimize"),
        "gate": ("library.operators.gate.agent_gate", "AgentGate"),
    }
    recipe = plan_experiment(comparison, tmp_path / "unused")["recipe"]
    operators = recipe["orchestrator"]["operators"]
    for stage, (module, name) in expected.items():
        assert (operators[stage]["module"], operators[stage]["name"]) == (module, name)
        implementation = resolve(f"{module}:{name}")
        assert implementation.__module__ == module
    frozen = plan_experiment(transfer, tmp_path / "unused")["recipe"]
    assert frozen["orchestrator"] == dict(use="evaluation", config={}, operators={})
    assert frozen["worker"] is None
