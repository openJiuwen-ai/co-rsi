# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Validate and route a prepared JiuwenSwarm Broker task."""

import asyncio
import math
import os
import sys
from dataclasses import asdict
from functools import partial
from pathlib import Path
from time import time

from corsi.adapters.shared.task_entry import run_prepared_task
from adapters.workers.jiuwenswarm import execute_worker
from corsi.agents.jiuwenswarm import runner as native
from corsi.substrate.json_io import load_json_strict
from corsi.substrate.process.supervision import ProcessRun

ENVIRONMENT = Path("/opt/corsi-backends/jiuwenswarm")


def remaining(deadline):
    value = deadline - time()
    if value <= 0:
        raise TimeoutError("Jiuwen Task deadline exceeded")
    return value


def checked_environment(deadline):
    """Bound the existing full environment check by the same Task deadline."""
    code = (
        "import json,sys; from corsi.agents.jiuwenswarm.environment import check_environment; "
        "print(json.dumps(check_environment(sys.argv[1])))"
    )

    async def check():
        run = ProcessRun()
        stdout, _ = await run.execute(
            [sys.executable, "-B", "-c", code, str(ENVIRONMENT)],
            b"",
            cwd=Path("/tmp"),
            env=dict(os.environ),
            timeout=remaining(deadline),
            output_limit=1024 * 1024,
            fail_on_output_limit=True,
        )
        if run.cleanup_error or run.process.returncode:
            raise RuntimeError("Jiuwen Task environment validation failed")
        return load_json_strict(stdout)

    metadata = asyncio.run(check())
    environment_error = "Jiuwen Task environment paths differ from its fixed image profile"
    if not isinstance(metadata, dict) or metadata.get("ready") is not True:
        raise ValueError(environment_error)
    if (
        metadata.get("source_dir") != str(ENVIRONMENT / "sources/jiuwenswarm")
        or metadata.get("python_executable") != str(ENVIRONMENT / "venv/bin/python")
    ):
        raise ValueError(environment_error)
    return metadata


def preflight(payload, *, source_build=False):
    required = {
        "backend",
        "config",
        "max_turns",
        "max_calls",
        "deadline",
        "timeout",
        "enable_file_tools",
        "upstream_stream",
    }
    optional = {"prompt_profile", "prompt_profile_identity", "worker_operation", "runtime_identity"}
    if source_build:
        optional.add("source_artifact")
    if not isinstance(payload,
        dict) or not required <= payload.keys() or payload.keys() - required - optional:
        raise ValueError("Invalid Jiuwen Task payload fields")
    if payload.get("runtime_identity") is not None:
        from corsi.agents.jiuwenswarm import release_identity

        if payload["runtime_identity"] != release_identity():
            raise ValueError("Jiuwen Task runtime identity differs from its controller")
    if source_build and ("source_artifact" not in payload or "worker_operation" in payload):
        raise ValueError("Jiuwen source Task requires an artifact and cannot provide a Worker")
    if (source_build
        or payload.get("worker_operation") is not None) and payload.get("runtime_identity") is None:
        raise ValueError("New Jiuwen source and Worker Tasks require a frozen runtime identity")
    if payload.get("prompt_profile") not in (None, "native", "qa_text_v1", "qa_skill_v1"):
        raise ValueError("Unsupported Jiuwen Task prompt_profile")
    if payload.get("prompt_profile") in ("qa_text_v1", "qa_skill_v1"):
        if payload.get("prompt_profile_identity") != native.prompt_profile_identity(
            payload["prompt_profile"]
        ):
            raise ValueError(
                "Jiuwen Task image prompt profile identity differs from its controller"
            )
    elif payload.get("prompt_profile_identity") is not None:
        raise ValueError("Native Jiuwen Task cannot carry a text profile identity")
    expected_backend = "jiuwenswarm-source" if source_build else "jiuwenswarm"
    if payload["backend"] != expected_backend or payload["enable_file_tools"] is not False:
        raise ValueError("Unsupported Jiuwen Task profile")
    if not isinstance(payload["upstream_stream"], bool):
        raise ValueError("Invalid Jiuwen Task transport policy")
    for name in ("max_turns", "max_calls"):
        if type(payload[name]) is not int or payload[name] <= 0:
            raise ValueError(name + " must be a positive integer")
    for name in ("deadline", "timeout"):
        if (
            type(payload[name]) not in (int, float)
            or not math.isfinite(payload[name])
            or payload[name] <= 0
        ):
            raise ValueError("Invalid Jiuwen Task " + name)
    config = payload["config"]
    fields = {"api_key", "base_url", "model_name", "max_tokens"}
    gateway_error = "Jiuwen Task must use the trusted model gateway"
    if not isinstance(config,
        dict) or config.keys() - fields - {"reasoning_effort"} or not fields <= config.keys():
        raise ValueError(gateway_error)
    if config["api_key"] != "task-local-placeholder" or config["base_url"] != "http://model-egress:8080/v1":
        raise ValueError(gateway_error)
    deadline = min(payload["deadline"], time() + payload["timeout"])
    remaining(deadline)
    metadata = checked_environment(deadline)
    operation = payload.get("worker_operation")
    if operation is not None:
        profile = payload.get("prompt_profile")
        if source_build or operation not in ("ask", "edit") or profile not in (None, "native"):
            raise ValueError("Invalid Jiuwen Worker operation or profile")
    return {name: config[name] for name in fields}, metadata, deadline


def execute(payload, question, source, working, private, checked, *, source_build=False):
    native_config, metadata, deadline = checked
    if payload.get("worker_operation") is not None:
        return execute_worker(payload, question, working, metadata, remaining(deadline))
    allowed = ("read_file",) if payload.get("prompt_profile") == "qa_skill_v1" else ()
    adapter_type = native.JiuwenSwarmAdapter
    runtime_options = dict(source_dir=metadata["source_dir"])
    if source_build:
        from corsi.agents.jiuwenswarm.source import task_tools
        from corsi.agents.jiuwenswarm.source.task import source_runtime

        allowed = task_tools(source, payload.get("prompt_profile"))
        adapter_type, runtime_options = source_runtime(payload["source_artifact"], private,
            metadata)
    native.load_agent_resources(source, allowed)
    adapter = adapter_type(
        native_config,
        **runtime_options,
        python_executable=metadata["python_executable"],
        max_turns=payload["max_turns"],
        timeout=remaining(deadline),
        allowed_tools=allowed,
        prompt_profile=payload.get("prompt_profile"),
    )
    output, steps, usage, error = adapter.run_task(
        source, question, working, ctx={"deadline": deadline}
    )
    if source_build:
        adapter.verify_artifact_tree()
        steps.append(dict(type="source_artifact", artifact=payload["source_artifact"]))
    return dict(output=output, steps=steps, usage=asdict(usage), error=error)


def main(*, source_build=False):
    run_prepared_task(
        partial(execute, source_build=source_build),
        preflight=partial(preflight, source_build=source_build),
        error_label="JiuwenTaskSetupError",
    )


def run_source_task():
    main(source_build=True)
