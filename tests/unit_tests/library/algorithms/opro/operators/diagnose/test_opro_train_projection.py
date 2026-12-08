# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""OPRO diagnosis ranks comparable Train facts and projects public examples."""

import json

import pytest

from corsi.contracts.interfaces import DiagnoseContext
from corsi.contracts.models import ScopeView
from library.algorithms.opro.operators.diagnose.opro_history_diagnoser import OPROHistoryDiagnoser


@pytest.mark.parametrize(
    "direction, expected",
    [
        ("maximize", [2, 3]),
        ("minimize", [2, 1]),
    ],
)
def test_history_top_k_is_presented_worst_to_best_without_model(direction, expected):
    inputs = dict(
        scored_texts=[dict(score=score, texts={"main.md": str(score)}) for score in (3, 1, 2)],
        baseline_texts={"main.md": "Initial"},
        public_train_inputs={"train-1": {"question": "Public question"}},
    )
    rollout = dict(
        conditions_id="condition",
        items=[
            dict(
                task_id="train-1",
                status="graded",
                scores=dict(primary=2),
                calls=[
                    dict(
                        stage="execute",
                        result=dict(
                            output=dict(answer="Public answer", trace="X" * 200000, private_judge="DO_NOT_SEND")
                        ),
                    )
                ],
            )
        ],
    )
    ctx = DiagnoseContext(
        call_id="a",
        config=dict(direction=direction, primary_metric="primary", seed=42),
        inputs=inputs,
    )
    operator = OPROHistoryDiagnoser(history_limit=2, few_shot_size=1)
    view = ScopeView("parent", {"main.md": b"Initial"})
    result = operator.diagnose(view, rollout, ctx)
    assert result == operator.diagnose(view, rollout, ctx)
    data = json.loads(result.summary)
    assert [row["score"] for row in data["history"]] == expected
    assert data["conditions_id"] == "condition"
    assert data["examples"][0]["input"]["question"] == "Public question"
    assert data["examples"][0]["outputs"][0]["answer"] == "Public answer"
    assert "DO_NOT_SEND" not in result.summary
    assert len(result.summary) < 4000
