# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared test components for streaming transport fixtures."""

import json
from io import BytesIO


def stream(events, done=True):
    raw = b": heartbeat\n\n" + b"".join(
        b"data: " + json.dumps(e).encode() + b"\n\n" for e in events
    )
    return BytesIO(raw + (b"data: [DONE]\n\n" if done else b""))
