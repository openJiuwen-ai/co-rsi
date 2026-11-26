# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Preserve opaque Responses items omitted by the pinned SDK's chat projection."""

import json
from contextlib import contextmanager

from openjiuwen.core.foundation.llm.utils.responses_utils import convert_messages


@contextmanager
def capture_response_items(model, captured):
    factory = model._client._make_responses_transport

    async def receive(response):
        if not response.is_success:
            return
        for line in reversed((await response.aread()).splitlines()):
            if line.startswith(b"data:") and line[5:].strip() != b"[DONE]":
                event = json.loads(line[5:])
                if event.get("type") == "response.completed":
                    captured.extend(event["response"].get("output", []))
                    return

    def transport_with_capture(**kwargs):
        transport = factory(**kwargs)
        connect = transport._get_client

        async def connect_with_capture():
            connection = await connect()
            connection.event_hooks["response"].append(receive)
            return connection

        transport._get_client = connect_with_capture
        return transport

    model._client._make_responses_transport = transport_with_capture
    try:
        yield
    finally:
        model._client._make_responses_transport = factory


def responses_input(messages, history):
    # Match newest first, consuming each recorded turn once. Hooks can
    # rebuild ordinary dictionaries, and repeated assistant text is valid.
    remaining = list(history)
    restored = {}
    for index in range(len(messages) - 1, -1, -1):
        message = messages[index]
        if message.get("role") != "assistant":
            continue
        call_ids = {call.get("id") for call in message.get("tool_calls") or []}
        for entry in range(len(remaining) - 1, -1, -1):
            original, items = remaining[entry]
            original_ids = {call.get("id") for call in original.get("tool_calls") or []}
            if message == original or call_ids & original_ids:
                restored[index] = items
                remaining.pop(entry)
                break

    replay = []
    for index, message in enumerate(messages):
        previous = restored.get(index)
        if previous is None:
            replay.extend(convert_messages([message])[1])
            continue

        # A hook can revise tool calls. Keep opaque items in provider order
        # and match each effective call with the result the loop will send.
        calls = {
            item["call_id"]: item for item in convert_messages([message])[1]
            if item.get("type") == "function_call"
        }
        for item in previous:
            if item.get("type") != "function_call":
                replay.append(item)
                continue
            effective = calls.pop(item.get("call_id"), None)
            if effective is not None:
                unchanged = all(item.get(key) == value for key, value in effective.items())
                replay.append(item if unchanged else effective)
        replay.extend(calls.values())
    return replay
