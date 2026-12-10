# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""System tests for HyperAgents (DGM-H) metacognitive self-modification, staged eval, baselines and resume."""

import json

import pytest

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from corsi.views.reporting import read_report
from tests.system_tests.library.algorithms.hyperagents.components import recipe

pytestmark = pytest.mark.usefixtures("direct_evaluation")


def _model_requests(tmp_path):
    return [json.loads(line) for line in (tmp_path / "model.jsonl").read_text().splitlines()]


def test_hyperagents_metacognitive_coevolution_staged_eval_and_val_selection(recipe_config, tmp_path):
    config = recipe(recipe_config, tmp_path)
    directory = tmp_path / "run"
    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=directory) as run:
        result = run.run()
        gen1 = run._kernel.journal.get("hyperagents:gen:1:state")
        assert len(gen1["archive"]) == 3  # root + V1 + V2
        v2_snapshot = gen1["archive"][2]["snapshot_id"]
        assert result["selected_version"] == v2_snapshot

    requests = _model_requests(tmp_path)
    diagnose_requests = [
        req for req in requests if "Active Meta Agent Strategy (Self-Referential)" in req[0]["content"]
    ]
    assert len(diagnose_requests) == 2
    # Gen 0 uses initial meta strategy; Gen 1 dynamically loads evolved meta strategy from V1!
    assert "INITIAL_META_STRATEGY" in diagnose_requests[0][0]["content"]
    assert "EVOLVED_META_STRATEGY_V1" in diagnose_requests[1][0]["content"]
    # Test split is never leaked into model requests
    assert '"split": "test"' not in json.dumps(requests)

    report = read_report(directory)
    eval_ids = {row["evaluation_id"] for row in report["evaluations"]}
    # Root (0.2 <= 0.4) only runs staged; V1 (0.6 > 0.4) and V2 (1.0 > 0.4) run staged + full
    assert "hyperagents:init:train:staged" in eval_ids
    assert "hyperagents:init:train:full" not in eval_ids
    assert "attempt-0:train:staged" in eval_ids
    assert "attempt-0:train:full" in eval_ids
    assert "attempt-1:train:staged" in eval_ids
    assert "attempt-1:train:full" in eval_ids


def test_hyperagents_no_selfimprove_rejects_meta_modifications(recipe_config, tmp_path):
    config = recipe(recipe_config, tmp_path, max_generation=1, run_baseline="no_selfimprove")
    directory = tmp_path / "run"
    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=directory) as run:
        result = run.run()
        gen0 = run._kernel.journal.get("hyperagents:gen:0:state")
        # Offline model tries to modify prompts/meta_agent.md -> rejected under no_selfimprove
        assert len(gen0["archive"]) == 1
        assert result["selected_version"] == gen0["archive"][0]["snapshot_id"]

    report = read_report(directory)
    terminal = report["attempts"][0]["terminal"]["event"]
    assert terminal["status"] == "rejected_filter"
    assert "no_selfimprove" in terminal["reason"]


def test_hyperagents_no_archive_only_exposes_parent_and_uses_latest(recipe_config, tmp_path):
    config = recipe(recipe_config, tmp_path, max_generation=2, run_baseline="no_archive")
    directory = tmp_path / "run"
    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=directory) as run:
        run.run()

    requests = _model_requests(tmp_path)
    diagnose_requests = [
        req for req in requests if "Active Meta Agent Strategy (Self-Referential)" in req[0]["content"]
    ]
    assert "parent_only (no_archive baseline)" in diagnose_requests[1][1]["content"]
    # Only 1 entry (the parent) appears in archive summary for gen 1
    assert diagnose_requests[1][1]["content"].count('"snapshot_id":') == 1


def test_hyperagents_resume_reuses_completed_generation_and_calls(recipe_config, tmp_path, monkeypatch):
    config = recipe(recipe_config, tmp_path, max_generation=2)
    directory = tmp_path / "run"
    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=directory) as run:
        original = run._kernel.checkpoint

        def interrupt(label):
            original(label)
            if label == "hyperagents:generation-committed":
                raise InterruptedError(label)

        monkeypatch.setattr(run._kernel, "checkpoint", interrupt)
        with pytest.raises(InterruptedError):
            run.run()

    calls_before_resume = len(_model_requests(tmp_path))
    assert calls_before_resume == 2  # gen0 diagnose + gen0 optimize

    with resume_run(directory) as run:
        result = run.run()
        gen1 = run._kernel.journal.get("hyperagents:gen:1:state")
        assert result["selected_version"] == gen1["archive"][2]["snapshot_id"]

    # Only gen1 diagnose + gen1 optimize are newly invoked; gen0 calls are never repeated
    assert len(_model_requests(tmp_path)) == 4
