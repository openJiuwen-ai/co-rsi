# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Experiment preparation freezes method and evaluation-only bindings."""

import json

import pytest
import yaml

from corsi.run.experiment import load_experiment
from corsi.run.experiment_run import execute
from corsi.run.experiment_scope import query_experiment_scope
from tests.support.liteagent_search import offline_scene as offline_scene
from tests.support.prompt_method import write_prompt_method_config
from tests.unit_tests.run.experiment_configurations import configuration, write_single_config


@pytest.mark.parametrize(
    "method,benchmark",
    [("gepa", "hotpotqa"), ("ace", "searchqa"), ("opro", "searchqa")],
)
@pytest.mark.usefixtures("configuration_checks")
def test_prepare_freezes_method_operators_and_instruction_path(tmp_path, monkeypatch, offline_scene, method, benchmark):
    config = write_prompt_method_config(tmp_path, monkeypatch, method, benchmark)
    root = tmp_path / "experiment"
    prepared, code = execute(root, config=config, offline=True, prepare_only=True)
    assert code == 0 and prepared["model_calls"] == 0
    frozen = yaml.safe_load((root / "input/recipe.yaml").read_text())
    flow = frozen["orchestrator"]
    assert flow["use"] == {"gepa": "population", "ace": "ace", "opro": "opro"}[method]
    assert frozen["scope"]["editable"] == ["prompts/alternate.md"]
    assert (root / "input/source/prompts/alternate.md").is_file()
    assert not (root / "input/source/prompts/system.md").exists()
    assert not (root / "run/archive.jsonl").exists()
    assert frozen["worker"]["client"]["config"]["upstream_stream"] is True
    receipt = json.loads((root / "reports/experiment.json").read_text())
    assert receipt["experiment"]["config"]["benchmark"]["use"] == benchmark
    for stage in ("diagnose", "optimize"):
        options = flow["operators"][stage]["config"]
        if method == "opro":
            assert "optimization_object" not in options
        else:
            assert options["optimization_object"]["paths"] == ["prompts/alternate.md"]
    if method == "gepa":
        assert flow["config"]["max_metric_calls"] == 7
        assert flow["config"]["reflection_minibatch_size"] == 2
    elif method == "ace":
        preview = query_experiment_scope(load_experiment(config)["config"], {})["selection"]
        updater = flow["operators"]["optimize"]
        assert preview["operators"]["optimize"] == updater
        assert updater["name"] == "ACEPlaybookUpdater"
        assert flow["config"]["batch_size"] == 2
        assert flow["config"]["max_reflection_rounds"] == 3
        assert flow["config"]["eval_steps"] == 1
    else:
        assert flow["config"]["candidate_count"] == 2
        assert flow["operators"]["diagnose"]["name"] == "OPROHistoryDiagnoser"
        assert "score" not in flow["operators"]
        assert frozen["loop"]["max_attempts"] == 1


@pytest.mark.usefixtures("configuration_checks")
def test_zero_attempt_gepa_prepare_freezes_evaluation_only(
    tmp_path,
    monkeypatch,
    offline_scene,
):
    from corsi.run import harness

    def unexpected_worker(*args, **kwargs):
        pytest.fail("Evaluation-only Recipe tried to select a Worker")

    monkeypatch.setattr(harness, "worker_selection", unexpected_worker)
    document = configuration(
        method="gepa",
        mode="evolution",
        dataset="sampled",
        overrides={
            "benchmark": {"config": {"counts": {"train": 1, "val": 1, "test": 1}}},
            "loop": {"max_attempts": 0},
        },
    )
    document["agent"]["worker"] = {"backend": "absent-worker"}
    document["recipe"] = "absent-method.yaml"
    path = tmp_path / "evaluation.yaml"
    write_single_config(path, document)
    root = tmp_path / "evaluation"
    prepared, code = execute(root, config=path, offline=True, prepare_only=True)
    assert code == 0 and prepared["model_calls"] == 0
    frozen = yaml.safe_load((root / "input/recipe.yaml").read_text())
    assert not (root / "run").exists()
    assert frozen["worker"] is None and frozen["orchestrator"]["operators"] == {}
    assert frozen["orchestrator"]["use"] == "evaluation"
