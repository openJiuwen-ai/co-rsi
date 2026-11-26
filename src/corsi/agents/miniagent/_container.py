# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Container-side MiniAgent entry point; the Broker owns host-side execution."""

import asyncio
import base64
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path


def _run(on_event):
    request_file = Path(os.environ.get("CORSI_TASK_REQUEST", "/tmp/corsi-task-request.json"))
    payload = json.loads(request_file.read_bytes())
    request_file.unlink()
    if payload.get("worker_operation") is not None:
        return asyncio.run(run_worker(payload, on_event))
    root = Path("/tmp/corsi-task")
    root.mkdir()
    source, working = root / "source", Path("/task")
    source.mkdir()
    working.mkdir(exist_ok=True)
    for name, data in payload["files"].items():
        path = source / name
        if not path.resolve().is_relative_to(source):
            raise ValueError("Unsafe task resource path")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64decode(data, validate=True))
    from corsi.agents.miniagent.runner import MiniAgentAdapter

    output, steps, usage, error = MiniAgentAdapter(
        payload["config"],
        max_turns=payload["max_turns"],
        timeout=payload["timeout"],
        enable_file_tools=payload.get("enable_file_tools", False),
        broker_owned=True, on_event=on_event,
        web={"gateway": payload["config"]["base_url"], "api_key": payload["config"]["api_key"]},
    ).run_task(source, payload["question"], working)
    return dict(output=output, steps=steps, usage=asdict(usage), error=error)


def main():
    with os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding="utf-8") as output:
        os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
        def on_event(event):
            print(json.dumps({"corsi_miniagent_event": event}), file=output, flush=True)

        print(json.dumps(_run(on_event)), file=output, flush=True)


async def run_worker(payload, on_event):
    from corsi.adapters.workers.miniagent import MiniAgentWorker
    from corsi.substrate.sandbox.payload import decode_files

    operation = payload["worker_operation"]
    if operation not in ("ask", "edit"):
        raise ValueError("Unsupported MiniAgent Worker operation")
    worker = MiniAgentWorker(
        payload["config"], max_turns=payload["max_turns"], timeout=payload["timeout"],
        resources="miniagent", isolated=True, broker_owned=True, on_event=on_event,
    )
    working = None
    record = worker._record(operation)
    if operation == "edit":
        working = Path("/tmp/task/workspace")
        working.mkdir(exist_ok=True)
        record["editable_rules"] = payload["worker_scope"]
        for name, content in decode_files(payload["files"]).items():
            path = working / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
    try:
        await worker._invoke(payload["question"], record, working)
    except RuntimeError:
        pass
    return dict(
        output=record["output"], steps=record.get("trace_events", []),
        usage=asdict(record["usage"]), error=record["error"],
    )


if __name__ == "__main__":
    main()
