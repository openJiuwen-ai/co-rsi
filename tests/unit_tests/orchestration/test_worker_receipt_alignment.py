# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Worker receipt outcomes agree across the managed invocation paths."""

from types import SimpleNamespace

import pytest

from corsi.contracts.interfaces import DiagnoseContext
from corsi.contracts.validation import InvalidOperatorOutput
from library.common.operators._shared.structured_prompt import invoke
from tests.support.worker_receipts import ReceiptModel, complete_receipt

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "fault", ["success", "top_failure", "child_failure", "incomplete", "truncated"]
)
def test_worker_receipt_decision_and_artifacts_agree_between_operator_paths(fault):
    import asyncio

    from corsi.orchestration.worker_capability import WorkerText, ask_resource_worker

    response = complete_receipt("valid-looking text")
    expected = None
    if fault == "top_failure":
        response["error"] = "top-level failure"
        expected = "Resource Worker failed: top-level failure"
    elif fault == "child_failure":
        response["records"][0]["error"] = "subrecord failure"
        expected = "Resource Worker failed: subrecord failure"
    elif fault == "incomplete":
        response["agent_usage"]["complete"] = False
        expected = "Resource Worker usage incomplete"
    elif fault == "truncated":
        response = SimpleNamespace(content="valid-looking text", finish_reason="length")
        expected = "Structured Worker response truncated"

    paths = [lambda ctx: invoke(ctx, "diagnosis", "fixture", {})]
    if fault != "truncated":
        paths += [
            lambda ctx: asyncio.run(WorkerText(ctx).invoke(messages=[])).content,
            lambda ctx: ask_resource_worker(ctx, "fixture")["output"],
        ]
    for run in paths:
        artifacts = {}
        ctx = DiagnoseContext(call_id="test", model=ReceiptModel(response), record=artifacts.__setitem__)
        if expected:
            with pytest.raises(InvalidOperatorOutput, match=expected):
                run(ctx)
            assert any(item.get("reason", "").startswith(expected) for item in artifacts.values())
        else:
            assert run(ctx) == "valid-looking text"
        evidence = response if isinstance(response, dict) else vars(response)
        assert evidence in artifacts.values()
