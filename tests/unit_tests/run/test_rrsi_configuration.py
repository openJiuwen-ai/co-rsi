# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""RRSI example settings and the Recipe's single-controller contract."""

import pytest
import yaml

from corsi.kernel.assembly import create_run
from corsi.kernel.recipe import RecipeError, normalize_recipe
from tests.unit_tests.library.algorithms.rrsi.rrsi_recipe import recipe
from tests.support.paths import PROJECT


def test_rrsi_example_resolves_current_base_without_data_or_model_calls():
    from corsi.run.experiment import load_experiment

    value = load_experiment(PROJECT / "examples/searchqa_harness/variants/liteagent-rrsi.yaml")[
        "config"
    ]
    assert value["loop"]["max_attempts"] == 4
    assert value["orchestrator"]["use"] == "rrsi"
    assert value["orchestrator"]["config"]["candidates_per_round"] == 2
    assert value["orchestrator"]["operators"]["optimize"]["use"] == "rrsi_patch"
    assert value["orchestrator"]["operators"]["filter"]["use"] == "rrsi_critic"
    assert value["benchmark"]["config"]["counts"] == dict(train=40, val=40, test=100)


def test_rrsi_rejects_a_legacy_second_controller_before_component_dispatch(tmp_path):
    value = recipe(tmp_path)
    value["ace"] = {}
    with pytest.raises(RecipeError):
        normalize_recipe(value, base_dir=tmp_path)
    assert not (tmp_path / "worker.jsonl").exists()


@pytest.mark.usefixtures("local_component_checks")
def test_rrsi_rejects_continuous_mutator_without_proposal_evidence_before_dispatch(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("CORSI_MODEL_API_KEY", "offline-test-placeholder")
    monkeypatch.setenv("CORSI_MODEL_BASE_URL", "http://127.0.0.1:1")
    value = recipe(tmp_path)
    fragment = yaml.safe_load(
        (PROJECT / "examples/jiuwenswarm_harness/continuous_session.yaml").read_text()
    )
    optimize = fragment["orchestrator"]["operators"]["optimize"]
    optimize["config"]["session"].update(
        directory=str(tmp_path / "conversation"),
        scope_id="independent-methods-0001",
        model="offline",
        input_fingerprint="a" * 64,
    )
    value["orchestrator"]["operators"]["optimize"] = optimize
    with pytest.raises(ValueError, match="declaring corsi.rrsi.proposal.v1"):
        with create_run(normalize_recipe(value, base_dir=tmp_path), run_dir=tmp_path / "run"):
            pytest.fail("Continuous delivery bypassed RRSI proposal evidence")
    assert not (tmp_path / "worker.jsonl").exists()
    assert not (tmp_path / "conversation").exists()
