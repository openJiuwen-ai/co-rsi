# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Submit an operator's structured prompt under its business artifact names."""

import json

from corsi.orchestration.worker_capability import invoke_worker


def invoke(ctx, name, template, data):
    messages = [
        dict(role="system", content=template),
        dict(role="user", content=json.dumps(data, ensure_ascii=False)),
    ]
    if ctx.record is None:
        raise ValueError("Managed model and artifact capabilities are required")
    ctx.record(f"{name}-input", dict(messages=messages))
    output, receipt = invoke_worker(
        ctx, f"{name}-response", messages=messages, error_artifact=f"{name}-error"
    )
    if (isinstance(receipt, dict) and 'agent_usage' in receipt
            and 'Return only JSON with summary and findings.' in template):
        stripped = output.strip()
        if stripped.startswith(('```json\n', '```\n')) and stripped.endswith('\n```'):
            from library.operators.optimize.skill_patch import document

            output = json.dumps(document(stripped), ensure_ascii=False)
            ctx.record('diagnosis-envelope', dict(kind='complete_json_fence'))
    return output
