# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Fixed entry inside a Broker-owned task, never part of an editable snapshot."""

import asyncio
import json
import os
from dataclasses import asdict
from pathlib import Path


def run_pinned_task():
    _run_task()


def run_source_task():
    _run_task(source_build=True)


def _run_task(*, source_build=False):
    from corsi.agents.codex.runner import CodexAdapter
    from corsi.substrate.sandbox.payload import decode_files

    path = Path(os.environ.get("CORSI_TASK_REQUEST", "/tmp/corsi-task-request.json"))
    request = json.loads(path.read_bytes())
    path.unlink()
    operation = request.get("worker_operation")
    if operation is not None and operation not in ("ask", "edit"):
        raise ValueError("Unsupported Codex Worker operation")
    working = Path("/task" if operation is None else "/tmp/task/workspace")
    working.mkdir(exist_ok=True)
    source = Path("/tmp/corsi-source") if operation is None else working
    source.mkdir(exist_ok=True)
    for name, data in decode_files(request["files"]).items():
        dest = source / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    adapter = CodexAdapter(
        request["config"],
        timeout=request["timeout"],
        max_calls=request["max_calls"],
        allow_web_search=request.get("allow_web_search", False),
        runtime_identity=request["runtime_identity"],
        _isolated_task=True,
    )
    artifact = request["source_artifact"] if source_build else None
    if source_build and (operation is not None or not isinstance(artifact, dict)):
        raise ValueError("Codex source Task requires a compiled Target artifact")
    answer, steps, usage, error = asyncio.run(adapter.arun_sdk(
        source if operation is None else None, request["question"], working,
        source_artifact=artifact,
    ))
    print(json.dumps(dict(output=answer, steps=steps, usage=asdict(usage), error=error)))
