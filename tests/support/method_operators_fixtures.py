# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared test components for method operators fixtures."""

import json


class Model:
    def __init__(self, *responses, native=False):
        self.responses = iter(responses)
        self.messages = []
        self.native = native

    async def invoke(self, *, messages):
        self.messages.append(messages)
        content = json.dumps(next(self.responses))
        return (
            dict(output=content, error=None, agent_usage=dict(complete=True))
            if self.native
            else content
        )


def obj(kind="instruction", paths=None):
    return dict(kind=kind, paths=["main.py"] if paths is None else paths)
