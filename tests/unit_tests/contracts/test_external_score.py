# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import copy

import pytest

from corsi.contracts.benchmark import Task
from corsi.substrate.evaluation.evaluator import _execution_result


def receipt():
    return dict(
        schema_version=1, snapshot_id="version", task_id="task", content_id="content", repetition=0,
        conditions_id="conditions", scores={"accuracy": 0.75}, artifacts=[],
    )


def test_execution_forwards_external_score_without_accepting_it():
    task = Task("task", "content", "train", {})
    external = receipt()
    result = _execution_result(dict(status="completed", output="answer", elapsed=1, score_receipt=external),
                               task, "version", None)
    assert result["score_receipt"] == external
    assert "scores" not in result
    external["scores"]["accuracy"] = 0
    assert result["score_receipt"]["scores"]["accuracy"] == 0.75


@pytest.mark.parametrize("change", [
    {"snapshot_id": "other"}, {"task_id": "other"}, {"content_id": "other"}, {"repetition": True},
    {"conditions_id": ""}, {"scores": {"accuracy": float("nan")}},
    {"scores": {"accuracy": True}}, {"artifacts": [{"path": "missing", "sha256": "0" * 64}]},
])
def test_execution_rejects_invalid_external_score(change):
    value = copy.deepcopy(receipt())
    value.update(change)
    with pytest.raises(ValueError, match="External score"):
        _execution_result(dict(status="completed", output="answer", elapsed=1, score_receipt=value),
                          Task("task", "content", "train", {}), "version", None)
