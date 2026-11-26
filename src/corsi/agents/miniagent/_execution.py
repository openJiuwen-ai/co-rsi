# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Host supervision for an already materialized MiniAgent candidate."""

import asyncio
import json
import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryFile
from threading import Thread
from time import perf_counter

from corsi.agents.miniagent._audit import TaskAudit, interrupted_delegations
from corsi.substrate.process.supervision import ProcessRun
from corsi.substrate.sandbox.miniagent_gateway import local_gateway
from corsi.substrate.telemetry.log_redaction import redact


def _secrets(config):
    values = []

    def collect(value):
        if isinstance(value, Mapping):
            for key, item in value.items():
                if isinstance(item, str) and str(key).upper().endswith(
                    ("API_KEY", "TOKEN", "SECRET", "PASSWORD", "BASE_URL")
                ):
                    values.append(item)
                else:
                    collect(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                collect(item)

    collect(config)
    collect(os.environ)
    return values


def _environment():
    names = {
        "PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "TMP", "TEMP", "TMPDIR",
        "LANG", "LC_ALL", "LC_CTYPE", "CORSI_EXECUTION_SCOPES",
    }
    return {name: value for name, value in os.environ.items() if name.upper() in names}


@dataclass
class AgentResult:
    status: str = "finished"
    output: str = ""
    messages: list = field(default_factory=list)
    usage: dict = field(default_factory=dict)
    error_message: str | None = None
    trace_events: list = field(default_factory=list)
    audit: dict = field(default_factory=dict)


def _terminal(value):
    if (
        not isinstance(value, dict)
        or not isinstance(value.get("stop_reason"), str)
        or not value["stop_reason"]
        or not isinstance(value.get("answer"), str)
        or not isinstance(value.get("messages"), list)
        or any(not isinstance(message, dict) for message in value["messages"])
        or type(value.get("turns")) is not int or value["turns"] < 0
    ):
        raise ValueError("Invalid MiniAgent result protocol")
    return value


async def execute_candidate(
    source, prompt, working, config, *, system_prompt_append="", enable_file_tools=False,
    session_id=None, history=None, broker_owned=False, on_event=None,
):
    llm = config.get("llm", {})
    timeout = config.get("timeout", 300)
    turns = config.get("max_turns", 10)
    max_calls = config.get("max_calls")
    if max_calls is None:
        max_calls = turns
    if type(max_calls) is not int or max_calls <= 0:
        raise ValueError("max_calls must be a positive integer")
    gateway = server = server_thread = None
    if broker_owned:
        if (
            llm.get("base_url") != "http://model-egress:8080/v1"
            or llm.get("api_key") != "task-local-placeholder"
        ):
            raise ValueError("MiniAgent Task requires its assigned model gateway")
        client = {key: llm[key] for key in (
            "base_url", "api_key", "model_name", "protocol", "llm_max_retries",
        )}
        web = config.get("web", {})
    else:
        gateway, server, client = local_gateway(
            llm, max_calls, timeout, web=config.get("web"),
            debug_llm_io=config.get("debug_llm_io", False),
            upstream_stream=config.get("upstream_stream", False),
        )
        server_thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        server_thread.start()
        web = {"gateway": client["base_url"], "api_key": client["api_key"]}
    request = {
        "question": prompt, "workspace_dir": str(source), "working_dir": str(working),
        "llm_config": client, "web_config": web, "max_turns": turns,
        "system_prompt_append": system_prompt_append,
        "enable_file_tools": enable_file_tools, "editable_paths": config.get("editable_paths"),
        "session_id": session_id, "conversation_history": history,
    }
    secrets = _secrets((config, client))
    process = ProcessRun()
    started = perf_counter()
    cancelled = None
    value = None
    error = None
    with TemporaryFile(mode="w+", encoding="utf-8") as stream:
        events = TaskAudit(stream, secrets, on_event)
        try:
            _, stderr = await process.execute(
                [sys.executable, "-I", "-B", str(Path(__file__).with_name("_entry.py"))],
                json.dumps(request).encode("utf-8"), cwd=working, env=_environment(),
                timeout=timeout, output_limit=4 * 1024 * 1024, fail_on_output_limit=True,
                on_stdout=events.receive,
            )
            if process.process.returncode:
                raise RuntimeError("MiniAgent process failed: " + stderr.decode("utf-8", errors="replace")[-4000:])
            value = _terminal(events.result)
        except asyncio.CancelledError as exc:
            cancelled = exc
            error = "CancelledError: caller cancelled MiniAgent"
        except Exception as exc:
            from corsi.substrate.evaluation.evaluator import ExecutionUncertain

            if isinstance(exc, ExecutionUncertain):
                raise
            error = redact(f"{type(exc).__name__}: {exc}", secrets)
        finally:
            if gateway is not None:
                def close():
                    try:
                        return gateway.settle(1)
                    finally:
                        server.shutdown()
                        server.server_close()
                        server_thread.join()
                cleanup = asyncio.create_task(asyncio.to_thread(close))
                while not cleanup.done():
                    try:
                        await asyncio.shield(cleanup)
                    except asyncio.CancelledError as exc:
                        cancelled = exc
                        error = "CancelledError: caller cancelled MiniAgent"
                audit = redact(cleanup.result(), secrets)
            else:
                audit = {}
        if value and value["stop_reason"] != "completed":
            error = error or value["stop_reason"]
        if value is None:
            for event in interrupted_delegations(
                events.events, "cancelled" if cancelled is not None else "interrupted",
            ):
                events.record(event)
        records = audit.get("records", [])
        recovered = bool(records) and not records[-1].get("error")
        failures = audit.get("violations", []) + [
            record["error"] for record in records
            if record.get("error") and not (recovered and record.get("retryable_timeout"))
        ]
        if failures:
            error = "; ".join(filter(None, (error, "TrustedModelGateway: " + "; ".join(failures))))
        result = AgentResult(
            status="error" if error else "finished",
            output=value["answer"] if value else "",
            messages=value["messages"] if value else events.messages,
            usage=dict(model_calls=records, turns=value["turns"] if value else 0,
                       trace_complete=value is not None and any(e["kind"] == "run_end" for e in events.events),
                       interrupted=value is None, audit_recovered=value is None and bool(events.events),
                       latency_ms=round((perf_counter() - started) * 1000, 3)),
            error_message=error, trace_events=events.events, audit=audit,
        )
    if cancelled is not None:
        cancelled.agent_result = result
        raise cancelled
    return result
