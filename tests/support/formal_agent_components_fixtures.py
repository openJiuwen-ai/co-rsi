# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared test components for formal agent components fixtures."""

import hashlib
import json
from pathlib import Path


class ArtifactSink:
    """Real artifact bytes without emulating POSIX directory durability."""

    def __init__(self, directory, *args, **kwargs):
        self.directory = Path(directory)

    def write_json(self, name, value):
        return self.write_json_artifact("preparation/" + name, value)

    def write_json_artifact(self, name, value):
        payload = json.dumps(value, allow_nan=False).encode()
        path = self.directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        return dict(path=name, sha256=hashlib.sha256(payload).hexdigest())
