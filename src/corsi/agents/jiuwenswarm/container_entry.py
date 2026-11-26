# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Trusted Jiuwen Task entry; the existing Broker owns its container lifecycle."""

import asyncio
import json
import math
import os
import sys
import time
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from corsi.substrate.json_io import load_json_strict
from corsi.substrate.metering.external_usage import UsageStats
from corsi.substrate.process.supervision import ProcessRun
from corsi.substrate.sandbox.payload import decode_files

ENVIRONMENT = Path("/opt/corsi-backends/jiuwenswarm")


def remaining(deadline):
    value = deadline - time.time()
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
    if (
        not isinstance(metadata, dict)
        or metadata.get("ready") is not True
        or metadata.get("source_dir") != str(ENVIRONMENT / "sources/jiuwenswarm")
        or metadata.get("python_executable") != str(ENVIRONMENT / "venv/bin/python")
    ):
        raise ValueError("Jiuwen Task environment paths differ from its fixed image profile")
    return metadata


def execute(payload, *, source_build=False):
    required = {
        "backend",
        "files",
        "question",
        "config",
        "max_turns",
        "max_calls",
        "deadline",
        "timeout",
        "enable_file_tools",
        "upstream_stream",
    }
    if (
        not isinstance(payload, dict)
        or not required <= set(payload)
        or set(payload) - required - {"prompt_profile", "prompt_profile_identity", "worker_operation", "runtime_identity"}
        - ({"source_artifact"} if source_build else set())
    ):
        raise ValueError("Invalid Jiuwen Task payload fields")
    if payload.get("runtime_identity") is not None:
        from corsi.agents.jiuwenswarm import release_identity

        if payload["runtime_identity"] != release_identity():
            raise ValueError("Jiuwen Task runtime identity differs from its controller")
    if source_build and ("source_artifact" not in payload or "worker_operation" in payload):
        raise ValueError("Jiuwen source Task requires an artifact and cannot provide a Worker")
    if (source_build or payload.get("worker_operation") is not None) and payload.get("runtime_identity") is None:
        raise ValueError("New Jiuwen source and Worker Tasks require a frozen runtime identity")
    if payload.get("prompt_profile") not in (None, "native", "qa_text_v1", "qa_skill_v1"):
        raise ValueError("Unsupported Jiuwen Task prompt_profile")
    if payload.get("prompt_profile") in ("qa_text_v1", "qa_skill_v1"):
        from corsi.agents.jiuwenswarm.runner import prompt_profile_identity

        if payload.get("prompt_profile_identity") != prompt_profile_identity(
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
    if type(payload["upstream_stream"]) is not bool:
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
    if (
        not isinstance(config, dict)
        or set(config) - fields - {"reasoning_effort"}
        or not fields <= set(config)
        or config["api_key"] != "task-local-placeholder"
        or config["base_url"] != "http://model-egress:8080/v1"
    ):
        raise ValueError("Jiuwen Task must use the trusted model gateway")
    if not isinstance(payload["question"], str) or not payload["question"].strip():
        raise ValueError("Task prompt must be non-empty")
    files = decode_files(payload["files"])
    deadline = min(payload["deadline"], time.time() + payload["timeout"])
    remaining(deadline)
    metadata = checked_environment(deadline)
    operation = payload.get("worker_operation")
    if operation is not None:
        if source_build or operation not in ("ask", "edit") or payload.get("prompt_profile") not in (None, "native"):
            raise ValueError("Invalid Jiuwen Worker operation or profile")
        return execute_worker(payload, files, metadata, deadline)
    with TemporaryDirectory(prefix="corsi-jiuwen-task-", dir="/tmp") as temporary:
        source = Path(temporary) / "source"
        source.mkdir()
        for name, content in files.items():
            path = source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        from corsi.agents.jiuwenswarm.runner import JiuwenSwarmAdapter, load_agent_resources

        allowed = ("read_file",) if payload.get("prompt_profile") == "qa_skill_v1" else ()
        load_agent_resources(source, allowed)
        working = Path("/task")
        working.mkdir(exist_ok=True)
        adapter_type = JiuwenSwarmAdapter
        runtime_options = dict(source_dir=metadata["source_dir"])
        if source_build:
            from corsi.agents.jiuwenswarm.source.task import source_runtime

            adapter_type, runtime_options = source_runtime(payload["source_artifact"], Path(temporary), metadata)
        adapter = adapter_type(
            {name: config[name] for name in fields},
            **runtime_options,
            python_executable=metadata["python_executable"],
            max_turns=payload["max_turns"],
            timeout=remaining(deadline),
            allowed_tools=allowed,
            prompt_profile=payload.get("prompt_profile"),
        )
        output, steps, usage, error = adapter.run_task(
            source, payload["question"], working, ctx={"deadline": deadline}
        )
        if source_build:
            adapter.verify_artifact_tree()
            steps.append(dict(type="source_artifact", artifact=payload["source_artifact"]))
        return dict(output=output, steps=steps, usage=asdict(usage), error=error)


def execute_worker(payload, files, metadata, deadline):
    """Use a trusted Worker template; candidate files are workspace data only."""
    from corsi.adapters.workers.jiuwenswarm import JiuwenSwarmWorker

    working = Path("/tmp/task/workspace")
    working.mkdir(exist_ok=True)
    for name, content in files.items():
        path = working / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    worker = JiuwenSwarmWorker(
        {key: value for key, value in payload["config"].items() if key != "reasoning_effort"},
        source_dir=metadata["source_dir"],
        python_executable=metadata["python_executable"],
        max_turns=payload["max_turns"],
        timeout=remaining(deadline),
        allow_create=True,
    )
    output = asyncio.run(worker._invoke(
        payload["question"], working if payload["worker_operation"] == "edit" else None
    ))
    record = worker.records[-1]
    return dict(output=output, steps=record["steps"], usage=asdict(record["usage"]), error=record["error"])


def main(*, source_build=False):
    request = Path(os.environ.get("CORSI_TASK_REQUEST", "/tmp/corsi-task-request.json"))
    try:
        payload = load_json_strict(request.read_bytes())
        request.unlink()
        result = execute(payload, source_build=source_build)
    except Exception as error:
        result = dict(
            output="",
            steps=[],
            usage=asdict(UsageStats()),
            error=f"JiuwenTaskSetupError: {type(error).__name__}: {error}",
        )
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
