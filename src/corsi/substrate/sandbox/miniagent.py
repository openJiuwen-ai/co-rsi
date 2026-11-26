# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""MiniAgent task payloads on the shared Broker, without daemon access."""

import asyncio
import base64
import json
import os
import threading
import time
import uuid
from pathlib import Path

from corsi.substrate.metering.external_usage import UsageStats, collect_usage

from .client import BrokerClient, SandboxError
from .payload import MAX_BYTES, decode_files, relative_path, stdout_bytes


def client_from_environment():
    return BrokerClient(
        os.environ["CORSI_BROKER_URL"],
        Path(os.environ["CORSI_BROKER_SECRET_FILE"]).read_text().strip(),
    )


def stdout_from_logs(encoded):
    return stdout_bytes(base64.b64decode(encoded, validate=True))


async def run_task(adapter, source, question, context=None):
    from corsi.substrate.sandbox.workspace_paths import checked_directory

    started = time.monotonic()
    if source is None:
        from corsi.agents.miniagent import RESOURCES

        source = RESOURCES
    root = checked_directory(Path(source))
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Task prompt must be non-empty")
    files, total = {}, 0
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError("Sandbox resources cannot contain links")
        if path.is_file():
            name = relative_path(path.relative_to(root).as_posix())
            with path.open("rb") as stream:
                data = stream.read(MAX_BYTES - total + 1)
            total += len(data)
            if total > MAX_BYTES:
                raise ValueError("Sandbox resources exceed the payload limit")
            files[name] = base64.b64encode(data).decode()
    context = context or {}
    execution_id = (
        context.get("execution_id") or os.environ.get("CORSI_EXECUTION_ID") or uuid.uuid4().hex
    )
    deadline = min(
        time.time() + adapter.timeout,
        float(context.get("deadline", os.environ.get("CORSI_EXECUTION_DEADLINE", "inf"))),
    )
    from corsi.substrate.sandbox.miniagent_gateway import client_settings

    llm = client_settings(
        dict(adapter.llm_config, model_api="chat_completions"),
        "http://model-egress:8080/v1", "task-local-placeholder",
    )
    payload = dict(
        files=files,
        question=question,
        config=llm,
        max_turns=adapter.max_turns,
        timeout=max(0.001, deadline - time.time()),
        enable_file_tools=adapter.enable_file_tools,
    )
    request = dict(
        run_id=context.get("run_id", "standalone"),
        execution_id=execution_id,
        task_id=context.get("task_id", execution_id),
        profile="container",
        deadline=deadline,
        image=adapter.container_image,
        argv=["/opt/corsi-env/bin/python", "-m", "corsi.agents.miniagent._container"],
        files={"corsi-task-request.json": base64.b64encode(json.dumps(payload).encode()).decode()},
        result_paths=[],
        gateway_ref=adapter.llm_config["model_name"],
    )
    client = client_from_environment()
    stopping = threading.Event()
    job = asyncio.create_task(asyncio.to_thread(client.execute, request, cancelled=stopping.is_set))
    try:
        observed = await asyncio.shield(job)
    except asyncio.CancelledError:
        stopping.set()
        try:
            await job
        except SandboxError:
            pass
        raise
    result = observed["result"]
    audit = json.loads(decode_files(result["audit"])["corsi-gateway-audit.json"])
    usage = collect_usage(audit["records"]) if audit["records"] else UsageStats()
    usage.latency_ms = round((time.monotonic() - started) * 1000, 3)
    if result["exit_code"] != 0 or result["timed_out"]:
        return "", [], usage, "Sandbox task failed or timed out"
    from corsi.adapters.targets.harness.broker import miniagent_logs

    value, _ = miniagent_logs(result["logs"])
    if not isinstance(value.get("output"), str) or not isinstance(value.get("steps"), list):
        raise ValueError("Invalid sandbox task output")
    steps = [
        step
        for step in value["steps"]
        if isinstance(step, dict)
        and step.get("type") not in ("model_usage", "trusted_model_gateway", "task_container")
    ]
    steps.extend(
        dict(type="model_usage", agent_id="trusted-gateway", **row) for row in audit["records"]
    )
    steps.append(
        dict(
            type="task_container",
            profile="container",
            execution_id=execution_id,
            resources=observed["resources"],
            removed=observed["cleanup_confirmed"],
        )
    )
    errors = audit["violations"] + [row["error"] for row in audit["records"] if row.get("error")]
    return (
        value["output"] if not errors else "",
        steps,
        usage,
        "; ".join(errors) if errors else value.get("error"),
    )
