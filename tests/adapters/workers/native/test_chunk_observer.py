# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Trusted downstream SSE and bounded Worker settlement through real local HTTP."""

import json
from io import BytesIO

from corsi.agents.miniagent.profiles.benchmark_runtime.model_gateway import read_chat_stream

USAGE = dict(prompt_tokens=4, completion_tokens=2, total_tokens=6)


def test_chunk_observer_preserves_tools_without_forwarding_role_or_premature_finish():
    events = [
        dict(choices=[dict(index=0, delta=dict(role="assistant"), finish_reason=None)]),
        dict(
            choices=[
                dict(
                    index=0,
                    delta=dict(
                        reasoning_content="think",
                        tool_calls=[
                            dict(
                                index=0,
                                id="call",
                                type="function",
                                function=dict(name="read_file", arguments="{"),
                            )
                        ],
                    ),
                    finish_reason=None,
                )
            ]
        ),
        dict(
            choices=[
                dict(
                    index=0,
                    delta=dict(tool_calls=[dict(index=0, function=dict(arguments="}"))]),
                    finish_reason="tool_calls",
                )
            ]
        ),
        dict(choices=[], usage=USAGE),
    ]
    raw = (
        b"".join(b"data: " + json.dumps(event).encode() + b"\n\n" for event in events)
        + b"data: [DONE]\n\n"
    )
    observed = []
    result = read_chat_stream(BytesIO(raw), 1, observe_chunk=observed.append)
    assert len(observed) == 2 and all("usage" not in chunk for chunk in observed)
    assert all(chunk["choices"][0]["finish_reason"] is None for chunk in observed)
    assert result["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"] == "{}"
    assert result["usage"] == USAGE
