# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Optional ``evaluation.pairwise`` port: one comparison per attempt, handed to ``decide_paired``."""

import copy
import json

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from tests.support.advanced_operators import advanced_config
from tests.support.recipe import journal

MODULE = "tests.support.pairwise_hook"


def paired_config(recipe_config, *, outcome="candidate_win", gate="PairedGate"):
    config = advanced_config(recipe_config)
    gate_config = config["orchestrator"]["operators"]["gate"]["config"]
    if gate == "PairedGate":
        config["orchestrator"]["operators"]["gate"] = dict(
            module=MODULE, name=gate, config=gate_config
        )
    config["evaluation"]["pairwise"] = dict(
        module=MODULE, name="Evaluator", config=dict(outcome=outcome)
    )
    return config


def calls(directory):
    path = directory / "pairwise-calls.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def test_recipe_without_pairwise_is_unchanged(recipe_config, tmp_path):
    config = advanced_config(recipe_config)
    recipe = normalize_recipe(copy.deepcopy(config), base_dir=tmp_path)
    assert "pairwise" not in recipe.config["evaluation"]
    with create_run(recipe, run_dir=tmp_path / "run") as run:
        assert "pairwise" not in run._kernel.config
        result = run.run()
    assert result["attempts"][0]["terminal"]["event"]["status"] == "promoted"
    assert calls(tmp_path / "run") == []


def test_pairwise_report_reaches_decide_paired_once_and_is_metered(recipe_config, tmp_path):
    recipe = normalize_recipe(paired_config(recipe_config), base_dir=tmp_path)
    assert recipe.config["evaluation"]["pairwise"]["config"] == dict(outcome="candidate_win")
    directory = tmp_path / "run"
    with create_run(recipe, run_dir=directory) as run:
        assert run._kernel.config["pairwise"]["gate_method"] == "decide_paired"
        run_id = run.run_id
        result = run.run()
    terminal = result["attempts"][0]["terminal"]["event"]
    assert terminal["status"] == "promoted" and terminal["reason"].endswith(
        ";pairwise=candidate_win"
    )
    (call,) = calls(directory)
    assert call["context"]["attempt_id"] == "attempt-0" and call["context"]["split"] == "val"
    assert call["parent"] != call["candidate"]
    # the evaluator sees the same Gate projections the Gate gets, so it can skip when L1 already decides
    assert {"metrics", "conditions"} <= set(call["context"]["candidate_gate"])
    assert call["context"]["parent_gate"]["split"] == "val"
    assert call["benchmark_config"]["log"].endswith("prepare.log")  # shares the benchmark's runtime
    committed = journal(directory, run_id).get("attempt-0:pairwise")
    assert committed["report"]["outcome"] == "candidate_win"
    assert result["usage"]["known_tokens"] == 70  # worker 60 + pairwise grading 10
    with resume_run(directory) as run:
        assert run.run() == result
    assert len(calls(directory)) == 1  # journaled: no second comparison on resume


def test_pairwise_outcome_can_reject(recipe_config, tmp_path):
    recipe = normalize_recipe(paired_config(recipe_config, outcome="parent_win"), base_dir=tmp_path)
    with create_run(recipe, run_dir=tmp_path / "run") as run:
        result = run.run()
    terminal = result["attempts"][0]["terminal"]["event"]
    assert (
        terminal["status"] == "rejected_gate" and terminal["reason"] == "reject:pairwise=parent_win"
    )


def test_gate_without_decide_paired_falls_back_to_decide(recipe_config, tmp_path):
    recipe = normalize_recipe(
        paired_config(recipe_config, outcome="parent_win", gate="retention"), base_dir=tmp_path
    )
    with create_run(recipe, run_dir=tmp_path / "run") as run:
        assert run._kernel.config["pairwise"]["gate_method"] == "decide"
        result = run.run()
    assert result["attempts"][0]["terminal"]["event"]["status"] == "promoted"
    assert len(calls(tmp_path / "run")) == 1
