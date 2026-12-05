# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Default loop control with fixed local evaluation and model fixtures."""

import json

import pytest

from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder
from tests.support.operator_pipeline import make_kernel


@pytest.mark.usefixtures("direct_evaluation")
@pytest.mark.parametrize(
    ("operations", "status"),
    [
        ([], "no_change"),
        ([dict(op="write", path="main.py", content="def bad(:")], "rejected_filter"),
    ],
)
def test_unchanged_or_invalid_candidate_keeps_parent(tmp_path, operations, status):
    kernel, root = make_kernel(tmp_path, response=json.dumps(dict(operations=operations)))
    result = kernel.run(root)
    assert result["versions"] == [root.snapshot_id]
    event = kernel.archive.get("attempt-0:terminal")["event"]
    assert event["status"] == status
    if status == "no_change":
        assert event["reason"] == "No actual diff"
        assert result["usage"]["known_tokens"] == 30
    assert kernel.snapshots.load(root.snapshot_id) == root


@pytest.mark.usefixtures("direct_evaluation")
def test_model_budget_stops_before_filter(tmp_path):
    kernel, root = make_kernel(tmp_path, token_limit=30, fail_all=True)
    result = kernel.run(root)
    baseline = EvaluationRecorder(kernel.archive).load("baseline")[-1]["report"]
    assert baseline["complete"] and baseline["coverage"] == 0
    assert baseline["failure_scored"] == baseline["planned"] == 2
    assert result["reason"] == "budget_exhausted" and result["versions"] == [root.snapshot_id]
    assert result["usage"]["known_tokens"] == 30
    assert kernel.journal.get("attempt-0:filter:start:0") is None
