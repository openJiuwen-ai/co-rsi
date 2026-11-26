# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared structured operators consume complete text without hiding usage failures."""

import json
from types import SimpleNamespace

import pytest

from corsi.contracts.interfaces import DiagnoseContext
from corsi.contracts.models import ScopeView
from corsi.contracts.validation import InvalidOperatorOutput
from library.operators._shared.structured_prompt import invoke
from library.operators.diagnose.structured_rca_diagnoser import StructuredRCADiagnoser
from tests.support.advanced_operators import report

pytestmark = pytest.mark.unit


class Model:
    def __init__(self, response):
        self.response = response
        self.calls = []

    async def invoke(self, **kwargs):
        self.calls.append(kwargs)
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def native(content):
    return dict(
        output=content,
        error=None,
        records=[dict(operation="ask")],
        agent_usage=dict(complete=True, call_count=1, usage=dict(input_tokens=3, output_tokens=2)),
    )


@pytest.mark.parametrize("shape", ["string", "content", "native"])
def test_structured_diagnosis_reads_supported_response_shapes(shape):
    finding = dict(
        observation="Train task did not meet the target",
        hypothesis="Use an explicit verification step",
        task_ids=["t0"],
        paths=["main.py"],
        components=["solver"],
        insufficient_evidence="No causal trace",
    )
    content = json.dumps(dict(summary="Investigate the implementation", findings=[finding]))
    response = {
        "string": content,
        "content": SimpleNamespace(content=content),
        "native": native(content),
    }[shape]
    model, artifacts = Model(response), {}
    ctx = DiagnoseContext(call_id="a", model=model, record=artifacts.__setitem__)
    result = StructuredRCADiagnoser({"solver": ["main.py"]}).diagnose(
        ScopeView("parent", {"main.py": b"code"}), report(), ctx
    )
    assert result.findings[0].hypothesis == finding["hypothesis"]
    assert result.findings[0].insufficient_evidence == "No causal trace"
    assert artifacts["diagnosis-input"]["messages"] == model.calls[0]["messages"]
    if shape == "native":
        assert artifacts["diagnosis-response"] == response
    else:
        assert artifacts["diagnosis-response"]["content"] == content


@pytest.mark.parametrize(
    "fault",
    [
        "incomplete",
        "error",
        "missing_usage",
        "invalid_usage",
        "missing_output",
        "nontext_output",
        "truncated",
    ],
)
def test_invalid_response_never_becomes_a_successful_diagnosis(fault):
    content = '{"summary":"looks valid","findings":[]}'
    response = native(content)
    if fault == "incomplete":
        response["agent_usage"]["complete"] = False
    elif fault == "error":
        response["error"] = "native task failed"
    elif fault == "missing_usage":
        response.pop("agent_usage")
    elif fault == "invalid_usage":
        response["agent_usage"] = None
    elif fault == "missing_output":
        response.pop("output")
    elif fault == "nontext_output":
        response["output"] = {"summary": "looks valid", "findings": []}
    else:
        response = SimpleNamespace(content=content, finish_reason="length")
    artifacts = {}
    ctx = DiagnoseContext(call_id="a", model=Model(response), record=artifacts.__setitem__)
    with pytest.raises(InvalidOperatorOutput):
        invoke(ctx, "diagnosis", "fixture", {})
    assert "diagnosis-response" in artifacts
    if isinstance(response, dict):
        assert artifacts["diagnosis-response"] == response


def test_provider_failure_preserves_error_and_original_exception():
    failure = RuntimeError("local injected failure")
    artifacts = {}
    ctx = DiagnoseContext(call_id="a", model=Model(failure), record=artifacts.__setitem__)
    with pytest.raises(RuntimeError, match="local injected failure") as caught:
        invoke(ctx, "diagnosis", "fixture", {})
    assert caught.value is failure
    assert artifacts["diagnosis-error"]["kind"] == "RuntimeError"


@pytest.mark.parametrize(
    "fault", ["success", "top_failure", "child_failure", "incomplete", "truncated"]
)
def test_worker_receipt_decision_and_artifacts_agree_between_operator_paths(fault):
    import asyncio

    from corsi.orchestration.worker_capability import WorkerText, ask_resource_worker

    response = native("valid-looking text")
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
        ctx = DiagnoseContext(call_id="test", model=Model(response), record=artifacts.__setitem__)
        if expected:
            with pytest.raises(InvalidOperatorOutput, match=expected):
                run(ctx)
            assert any(item.get("reason", "").startswith(expected) for item in artifacts.values())
        else:
            assert run(ctx) == "valid-looking text"
        evidence = response if isinstance(response, dict) else vars(response)
        assert evidence in artifacts.values()
