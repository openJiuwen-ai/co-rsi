# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Reuse A's component operators through native protocol and resource scopes."""

import json

import pytest

from library.common.operators.diagnose.component_rca import ComponentDiagnose
from tests.unit_tests.library.common.operators.component_workspace import config, workspace
from tests.unit_tests.library.common.operators.resource_responses import Model, context


def test_a_diagnosis_projects_train_and_expands_component_globs(tmp_path):
    store, root, scope = workspace(tmp_path)
    reply = json.dumps(
        dict(
            summary="Use Train observations",
            findings=[
                dict(
                    observation="Measured failure",
                    hypothesis="Implementation issue",
                    task_ids=["train-1"],
                    paths=["runtime/agent.py"],
                    components=["code"],
                    insufficient_evidence="",
                )
            ],
        )
    )
    model, recorded = Model([reply]), {}
    report = dict(
        split="train",
        snapshot_id=root.snapshot_id,
        private="TEST_SECRET",
        items=[
            dict(
                task_id="train-1",
                status="graded",
                scores=dict(correct=0),
                private="GATE_SECRET",
                calls=[
                    dict(
                        stage="execute",
                        result=dict(
                            output=dict(
                                task_prompt="TRAIN_QUESTION",
                                answer="wrong",
                                error=None,
                                private="PRIVATE_GOLD",
                            )
                        ),
                    )
                ],
            )
        ],
    )
    diagnosis = ComponentDiagnose(**config()).diagnose(
        store.view(root, scope), report, context(model, recorded)
    )
    assert diagnosis.findings[0].components == ("code",)
    assert recorded["component-map"]["components"]["code"] == ["runtime/agent.py"]
    sent = json.dumps(model.requests)
    assert "TRAIN_QUESTION" in sent and all(
        secret not in sent for secret in ("GATE_SECRET", "TEST_SECRET", "PRIVATE_GOLD")
    )
    assert "diagnosis-input" in recorded and "diagnosis-response" in recorded  # A's real artifacts.


@pytest.mark.parametrize("fault", ["usage", "filtered"])
def test_native_errors_are_rejected_before_a_parses_text(tmp_path, fault):
    store, root, scope = workspace(tmp_path)

    class BadModel:
        async def invoke(self, **kwargs):
            return dict(
                output='{"summary":"valid-looking","findings":[]}',
                error=None if fault == "usage" else "filtered",
                records=[],
                agent_usage=dict(complete=fault != "usage"),
            )

    with pytest.raises(ValueError, match="usage incomplete|Worker failed"):
        ComponentDiagnose(**config()).diagnose(
            store.view(root, scope),
            dict(split="train", snapshot_id=root.snapshot_id, items=[]),
            context(BadModel(), {}),
        )
