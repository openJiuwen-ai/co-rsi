# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Deliver usable Worker text while retaining the original receipt."""

import asyncio
from types import SimpleNamespace
from copy import deepcopy
import json
from uuid import uuid4

from corsi.adapters.workers.response import checked_response
from corsi.contracts.validation import InvalidOperatorOutput


def _artifact_value(receipt, *, omit_files):
    if isinstance(receipt, dict):
        return (
            {key: value for key, value in receipt.items() if key != "files"}
            if omit_files
            else receipt
        )
    if hasattr(receipt, "model_dump"):
        return receipt.model_dump(mode="json")
    return {
        "content": receipt if isinstance(receipt, str) else getattr(receipt, "content", None),
        "finish_reason": getattr(receipt, "finish_reason", None),
    }


async def call_worker(
    ctx,
    artifact,
    *,
    require_native=False,
    omit_files=False,
    error_artifact=None,
    require_record=True,
    **request,
):
    """Archive the reply before validation. Candidate bytes use the workspace channel."""
    record = ctx.record
    if ctx.model is None or (require_record and record is None):
        raise ValueError("Managed model and artifact capabilities are required")
    if "messages" in request:
        prepared = _diagnosis_request(request["messages"])
        if prepared is not request["messages"]:
            if record is not None:
                record("diagnosis-effective-input-" + uuid4().hex, dict(messages=prepared))
            request = dict(request, messages=prepared)
    try:
        receipt = await ctx.model.invoke(**request)
    except Exception as exc:
        result = getattr(exc, "result", None)
        if result is None:
            result = getattr(exc, "agent_result", None)
        if record is not None:
            if result is not None:
                record(artifact, _artifact_value(result, omit_files=omit_files))
            record(
                error_artifact or artifact + "-error",
                {"kind": type(exc).__name__, "reason": str(exc)},
            )
        raise

    if record is not None:
        record(artifact, _artifact_value(receipt, omit_files=omit_files))
    try:
        if (
            require_native
            or isinstance(receipt, dict)
            and receipt.keys() & {"output", "records", "agent_usage", "error"}
        ):
            return checked_response(receipt, operation=request.get("operation"))["output"], receipt
        if isinstance(receipt, dict):
            content, finish = receipt.get("content"), receipt.get("finish_reason")
        else:
            content = receipt if isinstance(receipt, str) else getattr(receipt, "content", None)
            finish = getattr(receipt, "finish_reason", None)
        if finish == "length":
            raise InvalidOperatorOutput(
                "Structured Worker response truncated (output token limit exhausted)"
            )
        if not isinstance(content, str):
            raise InvalidOperatorOutput("Structured Worker response requires text")
        return content, receipt
    except InvalidOperatorOutput as exc:
        if record is not None:
            record(
                error_artifact or artifact + "-error",
                {"kind": type(exc).__name__, "reason": str(exc)},
            )
        raise


def invoke_worker(ctx, artifact, **options):
    """Synchronous entry point for operators running in supervised processes."""
    return asyncio.run(call_worker(ctx, artifact, **options))


def ask_resource_worker(ctx, instruction):
    """Issue the resource editing text request and return its validated receipt."""
    _, receipt = invoke_worker(
        ctx,
        "resource-call-" + uuid4().hex,
        operation="ask",
        instruction=instruction,
        require_native=True,
    )
    return receipt


def _diagnosis_request(messages):
    # Match the managed diagnosis protocol, not arbitrary JSON/patch requests.
    if (len(messages) != 2 or messages[0].get("role") != "system"
            or messages[1].get("role") != "user"
            or "Return only JSON with summary and findings." not in messages[0].get("content", "")):
        return messages
    try:
        data = json.loads(messages[1]["content"])
        files, components, rollout = data["files"], data["components"], data["rollout"]
        # Native GEPA projects Train to task IDs/evidence and omits split.
        if not isinstance(files, dict) or not isinstance(components, dict) or rollout.get("split", "train") != "train":
            return messages
        references = dict(paths=sorted(files), components=sorted(components),
                          task_ids=sorted({item["task_id"] for item in rollout["items"]}))
    except (KeyError, TypeError, ValueError):
        return messages
    result = deepcopy(messages)
    result[0]["content"] += (
        '\n## Exact final diagnosis contract\n'
        'Return {"summary":"nonempty summary","findings":[{"observation":"nonempty observation",'
        '"hypothesis":"nonempty hypothesis","task_ids":[],"paths":[],"components":[],"insufficient_evidence":""}]}. '
        'Every finding must include all six keys, including components even when empty. '
        'Use [] for an unsupported reference, never omit its key. '
        'Each reference list must contain unique strings only from its corresponding allowlist below. '
        'paths refers only to visible parent resource files, never execution logs, output artifacts, '
        'trace paths, historical files or paths mentioned inside file contents. '
        'Describe other evidence in observation/hypothesis text. An empty findings list is valid. '
        'This constrains the final diagnosis; existing permitted history queries remain available.\n'
        + json.dumps(references, ensure_ascii=False) + '\n')
    return result


class WorkerText:
    def __init__(self, ctx):
        self.ctx = ctx

    async def invoke(self, *, messages):
        content, _ = await call_worker(
            self.ctx, "resource-call-" + uuid4().hex, messages=messages, require_native=True
        )
        return SimpleNamespace(content=content)
