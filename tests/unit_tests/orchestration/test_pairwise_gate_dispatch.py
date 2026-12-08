# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Dispatch the configured Gate with two real Validation reports and an optional comparison."""

import pytest

from corsi.contracts.models import FileState
from corsi.kernel.assembly import create_run
from corsi.kernel.recipe import normalize_recipe
from corsi.orchestration.runtime import OrchestrationRuntime
from corsi.substrate.storage.snapshot_store import build_snapshot
from tests.support.advanced_pipeline import advanced_config
from tests.support.pairwise_gate import calls as comparison_calls
from tests.support.pairwise_gate import paired_config


@pytest.mark.usefixtures("direct_evaluation")
@pytest.mark.parametrize(
    "gate,method,accepted,status",
    [
        ("PairedGate", "decide_paired", False, "rejected_gate"),
        ("retention", "decide", True, "promoted"),
    ],
    ids=["parent-win-rejects", "ordinary-gate-fallback"],
)
def test_parent_win_reaches_the_configured_gate_method(recipe_config, tmp_path, gate, method, accepted, status):
    recipe = normalize_recipe(paired_config(recipe_config, outcome="parent_win", gate=gate), base_dir=tmp_path)
    directory = tmp_path / "run"
    with create_run(recipe, run_dir=directory) as run:
        kernel = run._kernel
        assert kernel.config["pairwise"]["gate_method"] == method
        parent = kernel.snapshots.load(run.root_id)
        files = dict(parent.files)
        files["solver.py"] = FileState(b"def solve():\n    return 2\n")
        candidate = kernel.snapshots.save(build_snapshot(files, parent=parent))

        runtime = OrchestrationRuntime(kernel)
        attempt = "attempt-0"
        runtime.start(attempt, parent=parent.snapshot_id)
        baseline = runtime.evaluate("baseline", parent.snapshot_id, "val")
        child, parent_report = runtime.gate_reports(
            attempt,
            parent.snapshot_id,
            candidate.snapshot_id,
            parent_report=baseline,
            score_train=False,
        )
        decision = runtime.call(
            runtime.operators.gate,
            key=f"{attempt}:gate",
            stage_input=dict(
                attempt=attempt,
                parent=parent.snapshot_id,
                parent_report=parent_report,
                child_report=child,
                ctx=runtime.context(attempt, baseline=baseline),
            ),
        )
        assert decision.accepted is accepted
        if method == "decide_paired":
            assert decision.reason == "reject:pairwise=parent_win"
        runtime.conclude_gate(
            attempt,
            parent.snapshot_id,
            candidate.snapshot_id,
            decision,
            (parent_report, child),
            accept=decision.accepted,
        )
        assert runtime.terminal(attempt)["status"] == status
        assert kernel.journal.get(f"{attempt}:pairwise")["report"]["outcome"] == "parent_win"
    (comparison,) = comparison_calls(directory)
    assert comparison["parent"] == parent.snapshot_id
    assert comparison["candidate"] == candidate.snapshot_id
    assert not (tmp_path / "model.jsonl").exists()


@pytest.mark.usefixtures("local_component_checks")
def test_recipe_without_pairwise_keeps_standard_gate_binding(recipe_config, tmp_path):
    recipe = normalize_recipe(advanced_config(recipe_config), base_dir=tmp_path)
    assert "pairwise" not in recipe.config["evaluation"]
    directory = tmp_path / "run"
    with create_run(recipe, run_dir=directory) as run:
        assert "pairwise" not in run._kernel.config
        gate = run._kernel.config["operators"]["gate"]
        assert gate["name"] == "RetentionCostGate"
        assert run._kernel._gate_method("gate", "gate") is None
        assert run._kernel.journal.get("run") is None
        assert comparison_calls(directory) == []
