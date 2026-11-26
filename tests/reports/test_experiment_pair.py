# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Offline pair audit through prepared public experiment directories."""

import pytest

from corsi.run.experiment_run import execute
from tests.support.experiment_configs import write_config
from tests.support.pair_archive import pair as pair
from tools.verify_experiment_pair import verify

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "reason,allowed",
    [
        ("attempt_limit", True),
        ("evaluation_only", True),
        ("budget_exhausted", False),
        ("cancelled", False),
    ],
)
def test_pair_completion_accepts_public_frozen_evaluation_only(
    tmp_path, monkeypatch, reason, allowed
):
    import tools.verify_experiment_pair as tool

    (tmp_path / "run").mkdir()
    report = dict(
        complete_read=True,
        reason=reason,
        selected_version="v",
        evaluations=[dict(split="test", complete=True, snapshot_id="v")],
    )
    monkeypatch.setattr(tool, "read_report", lambda _: report)
    if allowed:
        assert tool.final_report(tmp_path, True) is report
        report["evaluations"][0]["snapshot_id"] = "other"
        with pytest.raises(ValueError, match="selected-version"):
            tool.final_report(tmp_path, True)
    else:
        with pytest.raises(ValueError, match="complete normally"):
            tool.final_report(tmp_path, True)


def test_prepared_pair_uses_public_inputs_without_models(pair):
    proof = verify(*pair)
    assert proof["passed"] and proof["model_calls"] == 0
    assert proof["experiments"] == [dict(status="prepared")] * 2
    assert not proof["changed_input_files"]


@pytest.mark.parametrize("method", ["gepa", "ace", "opro", "ahe"])
def test_common_baseline_pairs_with_every_method(pair, tmp_path, method):
    baseline, _ = pair
    config = tmp_path / f"{method}.yaml"
    import json

    frozen = json.loads((baseline / "reports/experiment.json").read_bytes())["experiment"]["config"]
    target = frozen["agent"]["target"]
    # This tests cross-method reuse at equal Task conditions. The public GEPA
    # defaults intentionally use their separate 32k baseline.
    write_config(
        config,
        method=method,
        dataset="sampled",
        overrides=dict(agent=dict(target=target), evaluation=frozen["evaluation"]),
    )
    candidate = tmp_path / method
    result, code = execute(candidate, config=config, prepare_only=True, offline=True)
    assert code == 0 and result["model_calls"] == 0
    assert verify(baseline, candidate)["passed"]


@pytest.mark.parametrize("change", ["worker", "search_budget", "operators", "training"])
def test_common_baseline_ignores_inactive_optimization_settings(pair, change):
    import json

    a, b = pair
    path = b / "reports/experiment.json"
    value = json.loads(path.read_text())
    config = value["experiment"]["config"]
    if change == "worker":
        config["agent"]["worker"]["model_env"] = "ANOTHER_WORKER_MODEL"
    elif change == "search_budget":
        config["loop"]["budget"]["token_limit"] = 123456
    elif change == "operators":
        config["orchestrator"]["operators"]["diagnose"] = dict(use="raw_passthrough")
    else:
        config["training"] = None
    path.write_text(json.dumps(value))
    assert verify(a, b)["passed"]


@pytest.mark.parametrize("change", ["evaluation", "seed"])
def test_common_baseline_preserves_scoring_conditions(pair, change):
    import json

    a, b = pair
    path = b / "reports/experiment.json"
    value = json.loads(path.read_text())
    config = value["experiment"]["config"]
    if change == "evaluation":
        config["evaluation"]["repetitions"] += 1
    else:
        config["loop"]["run_seed"] += 1
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        verify(a, b)


@pytest.mark.parametrize("mutation", ["resource", "members", "model", "incomplete", "transfer"])
def test_pair_rejects_incompatible_or_unfinished_inputs(pair, mutation):
    a, b = pair
    if mutation == "resource":
        (b / "input/source/skills/main/SKILL.md").write_text("Different initial skill")
    elif mutation == "members":
        (b / "input/dataset/test.jsonl").write_text("Different membership")
    elif mutation in ("model", "transfer"):
        import json

        path = b / "reports/experiment.json"
        value = json.loads(path.read_text())
        if mutation == "model":
            value["experiment"]["config"]["agent"]["target"]["max_tokens"] = 1
        else:
            value["experiment"]["config"]["transfer_from"] = "/missing/source"
        path.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        verify(a, b, require_complete=mutation == "incomplete")
