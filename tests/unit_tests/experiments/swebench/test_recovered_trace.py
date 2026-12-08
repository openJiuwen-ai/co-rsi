# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import pytest

from corsi.substrate.evaluation.evaluator import operator_feedback
from corsi.views.swebench_trace import scored_trace


@pytest.mark.parametrize("error, status", [("transient target failure", "completed"), (None, "failed")])
@pytest.mark.parametrize("stop_event", ["workspace_stop", "swebench_stop"])
def test_scored_pair_uses_only_final_successful_calls(error, status, stop_event):
    old_ref = dict(path="agent-outputs/failed.json", sha256="old")
    old_grade = dict(path="swebench-grades/failed.json", sha256="old")
    trace = dict(path="agent-outputs/recovered.json", sha256="new")
    grade = dict(path="swebench-grades/recovered.json", sha256="new")
    output = dict(task_id="task", repetition=0, snapshot_id="root", content_id="input", model_patch="")
    failed_output = dict(output, trace=[dict(type=stop_event, reason="output_limit")])
    completed_output = dict(output, trace=[dict(type=stop_event, reason="turn_limit")])
    item = dict(
        task_id="task",
        repetition=0,
        snapshot_id="root",
        status="graded",
        score_source="graded",
        scores=dict(resolved=0),
        calls=[
            dict(stage="execute", error=error, result=dict(status=status, output=failed_output, artifacts=[old_ref])),
            dict(stage="execute", result=dict(status="completed", output=completed_output, artifacts=[trace])),
            dict(stage="grade", error="transient grader failure", result=dict(artifacts=[old_grade])),
            dict(stage="grade", result=dict(artifacts=[grade])),
        ],
    )
    private = scored_trace(item, backend="dsh", content_id="input", private_grade=True)
    assert (private["trace"], private["grade"], private["resolved"]) == (trace, grade, 0)
    assert private["termination"] == "turn_limit"
    public = operator_feedback(dict(split="train", items=[item]))["items"][0]
    assert scored_trace(public, backend="jiuwenswarm", content_id="input")["trace"] == trace
    assert scored_trace(public, backend="dsh", content_id="input", private_grade=True) is None
    item["calls"].pop(1)
    assert scored_trace(item, backend="dsh", content_id="input", private_grade=True) is None
