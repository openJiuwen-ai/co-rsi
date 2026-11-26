# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Default operators, usage recording and persistent recovery with an offline model."""

import json

import pytest

from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder
from tests.support.operator_pipeline import make_kernel


@pytest.mark.parametrize("fail_all", [False, True])
def test_default_pipeline_records_model_usage_and_promotes_failure_scored_reports(
    tmp_path, fail_all
):
    kernel, root = make_kernel(tmp_path, fail_all=fail_all)
    result = kernel.run(root)
    assert len(result["versions"]) == 2 and result["selected_version"] == result["versions"][-1]
    assert result["usage"]["known_tokens"] == 30
    report = EvaluationRecorder(kernel.archive).load("baseline")[-1]["report"]
    assert report["complete"] and report["failure_scored"] == (2 if fail_all else 1)
    assert report["coverage"] == (0 if fail_all else 0.5)
    assert len((tmp_path / "model.jsonl").read_text().splitlines()) == 1
    artifacts = list((kernel.archive.directory / "executions").glob("*/artifacts/*.json"))
    named = {p.stem for p in artifacts if not p.stem.startswith("model-")}
    assert named == {"mutation-input", "mutation-response"}
    requests = [p for p in artifacts if p.stem.startswith("model-") and p.stem.endswith("-request")]
    responses = [
        p for p in artifacts if p.stem.startswith("model-") and p.stem.endswith("-response")
    ]
    assert len(artifacts) == 4 and len(requests) == len(responses) == 1
    assert requests[0].stem.removesuffix("-request") == responses[0].stem.removesuffix("-response")
    assert json.loads(requests[0].read_text())["messages"] == json.loads(
        (tmp_path / "model.jsonl").read_text().splitlines()[0]
    )
    assert json.loads(responses[0].read_text())["content"]
    recorded = {
        ref["path"]
        for record in kernel.archive.history()
        for ref in record["event"].get("artifacts", [])
    }
    assert all(
        str(p.relative_to(kernel.archive.directory)) in recorded for p in requests + responses
    )
    assert kernel.run(root) == result


@pytest.mark.parametrize(
    "operations,status,kind",
    [
        ([], "no_change", None),
        ([dict(op="write", path="reference.txt", content="bad")], "failed", "ScopeViolation"),
        (
            [
                dict(op="write", path="main.py", content="partial"),
                dict(op="replace", path="main.py", old_text="absent", new_text="x"),
            ],
            "failed",
            "FileOperationError",
        ),
        ([dict(op="write", path="main.py", content="def bad(:")], "rejected_filter", None),
    ],
)
@pytest.mark.usefixtures("direct_evaluation")
def test_failed_mutation_batch_never_commits_partial_candidate(tmp_path, operations, status, kind):
    kernel, root = make_kernel(tmp_path, response=json.dumps(dict(operations=operations)))
    result = kernel.run(root)
    assert result["versions"] == [root.snapshot_id]
    event = kernel.archive.get("attempt-0:terminal")["event"]
    assert event["status"] == status
    if status == "no_change":
        assert result["usage"]["known_tokens"] == 30
    if kind:
        assert kind in event["reason"]
        assert kernel.journal.get("attempt-0:optimize") is None
        assert list(kernel.archive.directory.glob("executions/*/artifacts/mutation-error.json"))
    assert kernel.snapshots.load(root.snapshot_id) == root


@pytest.mark.usefixtures("direct_evaluation")
def test_model_invalid_response_is_saved_without_candidate(tmp_path):
    kernel, root = make_kernel(tmp_path, response="not JSON")
    result = kernel.run(root)
    assert result["versions"] == [root.snapshot_id]
    event = kernel.archive.get("attempt-0:terminal")["event"]
    assert "InvalidOperatorOutput" in event["reason"]
    assert result["usage"]["known_tokens"] == 30
    artifact = next(kernel.archive.directory.glob("executions/*/artifacts/mutation-response.json"))
    assert json.loads(artifact.read_text())["content"] == "not JSON"


def test_model_retry_uses_new_execution_and_counts_failed_call(tmp_path):
    kernel, root = make_kernel(tmp_path, model_failures=1)
    result = kernel.run(root)
    assert len(result["versions"]) == 2
    assert result["usage"]["known_tokens"] == 60
    assert len((tmp_path / "model.jsonl").read_text().splitlines()) == 2
    assert kernel.journal.get("attempt-0:optimize:start:1") is not None


@pytest.mark.usefixtures("direct_evaluation")
def test_model_budget_stops_before_filter(tmp_path):
    kernel, root = make_kernel(tmp_path, token_limit=30)
    result = kernel.run(root)
    assert result["reason"] == "budget_exhausted" and result["versions"] == [root.snapshot_id]
    assert result["usage"]["known_tokens"] == 30
    assert kernel.journal.get("attempt-0:filter:start:0") is None


@pytest.mark.usefixtures("local_component_checks")
@pytest.mark.parametrize("outcome", ["limit", "failure", "success"])
def test_managed_workspace_counts_each_write_and_commits_only_complete_batch(
    recipe_config, tmp_path, outcome
):
    from corsi.kernel.assembly import create_run
    from corsi.kernel.recipe import normalize_recipe

    recipe_config["worker"] = None
    recipe_config["orchestrator"]["operators"]["optimize"] = {
        "module": "tests.support.recipe_components",
        "name": "WorkspaceEdit",
        "config": {"fail_after_first": outcome == "failure"},
        "workspace": {"max_operations": 1 if outcome == "limit" else 2},
    }
    with create_run(
        normalize_recipe(recipe_config, base_dir=tmp_path), run_dir=tmp_path / "run"
    ) as run:
        result = run.run()
        kernel = run._kernel
        archive = kernel.archive
        (first_write,) = archive.directory.glob("executions/*/artifacts/first-write.json")
        assert json.loads(first_write.read_bytes()) == {"path": "solver.py"}
        if outcome == "success":
            assert len(result["versions"]) == 2
            assert (
                kernel.snapshots.load(result["selected_version"])
                .files["solver.py"]
                .content.endswith(b"return 3\n")
            )
        else:
            terminal = archive.get("attempt-0:terminal")["event"]
            expected = "exceeds edit budget" if outcome == "limit" else "failure after first write"
            assert expected in terminal["reason"] and terminal["status"] == "failed"
            assert result["versions"] == [run.root_id]
            assert kernel.journal.get("attempt-0:optimize") is None
            assert (
                kernel.snapshots.load(run.root_id)
                .files["solver.py"]
                .content.endswith(b"return 1\n")
            )
        assert not list((archive.directory / "workspaces").iterdir())
