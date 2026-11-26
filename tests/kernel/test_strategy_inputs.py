# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import copy
from types import SimpleNamespace

import pytest

from corsi.contracts.models import DiagnosisReport, DiagnosticFinding
from corsi.contracts.validation import InvalidOperatorOutput, validate_diagnosis
from corsi.kernel.execution.supervisor import decode, encode
from corsi.kernel.runtime import Kernel
from corsi.substrate.evaluation.evaluator import validation_feedback
from tests.support.advanced_operators import report

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "change", ["content", "seed", "runtime", "grader", "repetitions", "manual"]
)
def test_cache_must_match_content_and_evaluation_conditions(monkeypatch, change):
    cached = report()
    baseline = report(split="val")
    baseline["conditions"]["tasks"] = [["gate", "private-content"]]
    event = dict(
        snapshot=dict(snapshot_id="parent"), metadata=dict(complete=True), evaluation_id="cached"
    )
    archive = SimpleNamespace(query=lambda **kwargs: [dict(event=event)])
    recorder = SimpleNamespace(load=lambda identity: [dict(report=cached)])
    monkeypatch.setattr("corsi.kernel.runtime.EvaluationRecorder", lambda _: recorder)
    kernel = SimpleNamespace(
        archive=archive,
        tasks=[
            SimpleNamespace(task_id=f"t{i}", content_id="content", split="train") for i in range(2)
        ],
    )
    assert len(Kernel._cached_rollouts(kernel, "parent", baseline)) == 1
    if change == "manual":
        event["metadata"]["invocation"] = "manual"
    elif change == "content":
        kernel.tasks[0].content_id = "new"
    else:
        cached["conditions"][change] = "changed"
    assert Kernel._cached_rollouts(kernel, "parent", baseline) == ()


def test_gate_projection_does_not_publish_private_outputs():
    value = report(split="val")
    value["items"][0].update(
        output="private-answer", reason="private-grader-detail", artifacts=["secret"]
    )
    value["artifacts"] = ["private"]
    original = copy.deepcopy(value)
    projected = validation_feedback(value)
    assert projected["items"][0] == dict(
        task_id="t0", repetition=0, status="graded", scores=dict(score=1, target_cost=2)
    )
    assert "private" not in str(projected)
    projected["items"][0]["scores"]["score"] = 99
    assert value == original


def test_diagnosis_boundary_rechecks_evidence_and_wire_roundtrip():
    valid = DiagnosisReport(
        "parent",
        "summary",
        (DiagnosticFinding("observed", "hypothesis", ("t0",), ("main.py",), ("solver",), ""),),
    )
    assert decode(encode(valid)) == valid
    assert (
        validate_diagnosis(valid, parent_id="parent", task_ids=("t0",), paths=("main.py",)) is valid
    )
    with pytest.raises(InvalidOperatorOutput, match="evidence"):
        validate_diagnosis(valid, parent_id="parent", task_ids=("different",), paths=("main.py",))
    # Existing persisted plain diagnoses decode with empty structured findings.
    assert (
        decode(
            {
                "$type": "DiagnosisReport",
                "fields": {"parent_snapshot_id": "parent", "summary": "plain"},
            }
        ).findings
        == ()
    )


def test_legacy_diagnosis_decodes_and_publishes_current_summary():
    from corsi.kernel.execution.supervisor import decode, encode

    fields = {"parent_snapshot_id": "p", "summary_markdown": "**Observation**"}
    report = decode({"$type": "DiagnosisReport", "fields": fields})
    assert report.summary == "**Observation**"
    assert report.plan is None
    published = encode(report)["fields"]
    assert published["summary"] == report.summary
    assert "summary_markdown" not in published
