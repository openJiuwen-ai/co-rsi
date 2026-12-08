# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""C-side diagnosis requests distinguish resource references from trace paths."""

import asyncio
import json
from copy import deepcopy
from types import SimpleNamespace

import pytest

from corsi.orchestration.worker_capability import WorkerText
from library.common.operators.diagnose.llm_diagnoser import PROMPT_TEMPLATE, parse_diagnosis
from tests.unit_tests.library.common.operators.resource_responses import Model, context


def request():
    data = dict(
        files={"prompts/system.md": "Read evidence"},
        components={"instruction": ["prompts/system.md"]},
        rollout=dict(split="train", items=[dict(task_id="train-1", trace="agent-outputs/log.json")]),
    )
    return [dict(role="system", content=PROMPT_TEMPLATE), dict(role="user", content=json.dumps(data))]


@pytest.mark.parametrize("projected", [False, True])
def test_effective_request_has_complete_schema_and_current_reference_allowlists(projected):
    messages = request()
    if projected:
        data = json.loads(messages[1]["content"])
        del data["rollout"]["split"]
        messages[1]["content"] = json.dumps(data)
    original = deepcopy(messages)
    model, records = Model(['{"summary":"No supported change","findings":[]}']), {}
    result = asyncio.run(WorkerText(context(model, records)).invoke(messages=messages))
    sent = model.requests[0]["messages"]
    assert messages == original
    assert "all six keys, including components even when empty" in sent[0]["content"]
    assert "never execution logs" in sent[0]["content"]
    allowed = json.loads(sent[0]["content"].splitlines()[-1])
    assert allowed == dict(paths=["prompts/system.md"], components=["instruction"], task_ids=["train-1"])
    assert sent[1] == messages[1]
    effective = [value for key, value in records.items() if key.startswith("diagnosis-effective-input-")]
    assert effective == [dict(messages=sent)]
    assert len(model.requests) == 1
    assert result.content == '{"summary":"No supported change","findings":[]}'


@pytest.mark.parametrize("bad", ["missing_component", "trace_path", "private_task"])
def test_invalid_model_output_still_fails_without_repair_or_retry(bad):
    finding = dict(
        observation="Wrong answer",
        hypothesis="Reason more carefully",
        task_ids=["train-1"],
        paths=["prompts/system.md"],
        components=["instruction"],
        insufficient_evidence="",
    )
    if bad == "missing_component":
        del finding["components"]
    elif bad == "trace_path":
        finding["paths"].append("agent-outputs/log.json")
    else:
        finding["task_ids"] = ["sealed-1"]
    body = json.dumps(dict(summary="Train diagnosis", findings=[finding]))
    model = Model([body])
    reply = asyncio.run(WorkerText(context(model, {})).invoke(messages=request()))
    with pytest.raises(ValueError):
        parse_diagnosis(
            reply.content,
            SimpleNamespace(snapshot_id="parent", files={"prompts/system.md": b""}),
            dict(items=[dict(task_id="train-1")]),
            {"instruction": []},
        )
    assert reply.content == body
    assert len(model.requests) == 1


@pytest.mark.parametrize("kind", ["patch", "private_split"])
def test_unrelated_requests_are_not_augmented(kind):
    messages = request()
    if kind == "patch":
        messages[0]["content"] = "Return JSON operations for a patch."
    else:
        data = json.loads(messages[1]["content"])
        data["rollout"]["split"] = "test"
        messages[1]["content"] = json.dumps(data)
    model, records = Model(["unchanged"]), {}
    asyncio.run(WorkerText(context(model, records)).invoke(messages=messages))
    assert model.requests[0]["messages"] is messages
    assert not any(key.startswith("diagnosis-effective-input-") for key in records)
