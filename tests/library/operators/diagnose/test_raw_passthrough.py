# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Diagnostic feedback remains complete when mutation prompts are truncated."""

import json

import pytest

from corsi.contracts.interfaces import DiagnoseContext, OptimizeContext
from library.operators.diagnose.raw_passthrough import RawPassthrough
from library.operators.optimize.direct_llm_patch import DirectLLMPatch
from tests.support.operator_pipeline import make_kernel

pytestmark = pytest.mark.unit


def test_diagnosis_keeps_complete_public_feedback_and_truncation_is_only_in_prompt(tmp_path):
    kernel, root = make_kernel(tmp_path)
    view = kernel.snapshots.view(root, kernel.scope)
    feedback = dict(
        snapshot_id=root.snapshot_id,
        split="train",
        items=[
            dict(task_id="ok", output="x" * 200),
            dict(task_id="bad", status="error", reason="failure"),
        ],
    )
    diagnosis = RawPassthrough().diagnose(view, feedback, DiagnoseContext(call_id="a"))
    assert json.loads(diagnosis.summary) == feedback
    records = {}

    class Model:
        async def invoke(self, **kwargs):
            return '{"operations": []}'

    with kernel.snapshots.edit(root, kernel.scope) as candidate:
        DirectLLMPatch("Improve", evidence_chars=10).optimize(
            candidate,
            diagnosis,
            OptimizeContext(call_id="a", model=Model(), record=records.__setitem__),
        )
    data = json.loads(records["mutation-input"]["messages"][1]["content"])
    assert data["omissions"] and data["feedback"]["items"][0]["task_id"] == "ok"
    assert "secret.txt" not in str(data)
    assert {f["path"]: f["access"] for f in data["files"]} == {
        "main.py": "editable",
        "reference.txt": "readonly",
    }
    assert json.loads(diagnosis.summary) == feedback
