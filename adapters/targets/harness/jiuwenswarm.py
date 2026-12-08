# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Validate and route a prepared JiuwenSwarm Broker task."""

import asyncio
import json
import math
import os
import sys
from dataclasses import asdict
from functools import partial
from hashlib import sha256
from pathlib import Path
from time import time

from adapters.workers.jiuwenswarm import execute_worker
from corsi.adapters.shared.task_entry import run_prepared_task
from corsi.agents.jiuwenswarm import runner as native
from corsi.substrate.json_io import load_json_strict
from corsi.substrate.process.supervision import ProcessRun
from corsi.substrate.sandbox.task_workspace import LEGACY_STOP_EVENT

ENVIRONMENT = Path("/opt/corsi-backends/jiuwenswarm")
WORKSPACE_TOOLS = ("read_file", "write_file", "list_files")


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
    if metadata.get("source_dir") != str(ENVIRONMENT / "sources/jiuwenswarm") or metadata.get(
        "python_executable"
    ) != str(ENVIRONMENT / "venv/bin/python"):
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
    optional = {
        "prompt_profile",
        "prompt_profile_identity",
        "worker_operation",
        "runtime_identity",
    }
    if source_build:
        optional.add("source_artifact")
    if not isinstance(payload, dict) or not required <= payload.keys() or payload.keys() - required - optional:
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
        if payload.get("prompt_profile_identity") != native.prompt_profile_identity(payload["prompt_profile"]):
            raise ValueError("Jiuwen Task image prompt profile identity differs from its controller")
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
        if type(payload[name]) not in (int, float) or not math.isfinite(payload[name]) or payload[name] <= 0:
            raise ValueError("Invalid Jiuwen Task " + name)
    config = payload["config"]
    fields = {"api_key", "base_url", "model_name", "max_tokens"}
    gateway_error = "Jiuwen Task must use the trusted model gateway"
    if not isinstance(config, dict) or config.keys() - fields - {"reasoning_effort"} or not fields <= config.keys():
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


def execute(
    payload,
    question,
    source,
    working,
    private,
    checked,
    *,
    source_build=False,
    allowed_tools=None,
    compact_observations=False,
    runs_root=None,
):
    """Run a prepared JiuwenSwarm task with optional caller-owned resource settings."""
    native_config, metadata, deadline = checked
    if payload.get("worker_operation") is not None:
        return execute_worker(payload, question, working, metadata, remaining(deadline))

    profile = payload.get("prompt_profile")
    allowed = ("read_file",) if profile == "qa_skill_v1" else ()
    adapter_type = native.JiuwenSwarmAdapter
    runtime_options = dict(source_dir=metadata["source_dir"])
    if source_build:
        from corsi.agents.jiuwenswarm.source import task_tools
        from corsi.agents.jiuwenswarm.source.task import source_runtime

        allowed = task_tools(source, profile)
        adapter_type, runtime_options = source_runtime(payload["source_artifact"], private, metadata)
    if allowed_tools is not None:
        allowed = allowed_tools
    if runs_root is not None:
        runtime_options["runs_root"] = runs_root

    native.load_agent_resources(source, allowed)
    adapter = adapter_type(
        native_config,
        **runtime_options,
        python_executable=metadata["python_executable"],
        max_turns=payload["max_turns"],
        timeout=remaining(deadline),
        allowed_tools=allowed,
        prompt_profile=profile,
    )
    output, steps, usage, error = adapter.run_task(
        source,
        question,
        working,
        ctx={"deadline": deadline, "compact_observations": compact_observations},
    )
    if source_build:
        adapter.verify_artifact_tree()
        steps.append(dict(type="source_artifact", artifact=payload["source_artifact"]))
    return dict(output=output, steps=steps, usage=asdict(usage), error=error)


def _select_workspace_tools(source):
    """Apply the task tool policy to the disposable candidate copy."""
    import yaml

    from corsi.agents.jiuwenswarm import validate_agent

    declaration = source / "agent.yaml"
    selection = (
        validate_agent(declaration.read_bytes())
        if declaration.is_file()
        else {"mode": "agent.work.normal", "skills": []}
    )
    selection["tools"] = list(WORKSPACE_TOOLS)
    declaration.write_text(yaml.safe_dump(selection), encoding="utf-8")


def _bind_skill_instructions(source, skills):
    """Load selected guidance without granting file access outside the repository."""
    if not skills:
        return None
    import yaml

    from corsi.agents.jiuwenswarm import validate_agent

    declaration = source / "agent.yaml"
    selection = validate_agent(declaration.read_bytes())
    prompt = source / selection.get("prompts", {}).get("system", "prompts/system.md")
    instructions = [prompt.read_text(encoding="utf-8").rstrip()]
    files = {}
    for skill in skills:
        relative = f"skills/{skill}/SKILL.md"
        content = (source / relative).read_bytes()
        if len(content) > 32 * 1024:
            raise ValueError("Jiuwen workspace Skill exceeds the instruction limit: " + relative)
        files[relative] = sha256(content).hexdigest()
        body = content.decode("utf-8").split("---", 2)[2].strip()
        instructions.append(f"## Selected skill: {skill}\n\n{body}")
    assembled = ("\n\n".join(instructions) + "\n").encode("utf-8")
    prompt.write_bytes(assembled)
    selection["skills"] = []
    declaration.write_text(yaml.safe_dump(selection), encoding="utf-8")
    # Historical evaluations read this trace event name.
    return dict(type="swebench_skill_instructions", files=files, instructions_sha256=sha256(assembled).hexdigest())


def validate_workspace_resources(root, *, prompt_profile=None):
    """Validate fixed Target resources before sending files to the workspace Task."""
    allowed_tools = () if prompt_profile == "qa_text_v1" else ("read_file",)
    native.load_agent_resources(root, allowed_tools)


def validate_source_workspace_resources(root, *, prompt_profile=None):
    """Validate source Target resources under its selected workspace tool policy."""
    from corsi.agents.jiuwenswarm.source import task_tools

    allowed_tools = WORKSPACE_TOOLS if prompt_profile in (None, "native") else task_tools(root, prompt_profile)
    native.load_agent_resources(root, allowed_tools)


def _workspace_closed(steps):
    return any(step.get("type") == "process_lifecycle" and _lifecycle_closed(step["lifecycle"]) for step in steps)


def _settled_stop(error):
    """Classify native terminal errors after the process has closed."""
    if not isinstance(error, str):
        return None
    try:
        detail = json.loads(error)
    except ValueError:
        return None
    if not isinstance(detail, dict):
        return None
    if detail.get("code") == "TURN_LIMIT_EXCEEDED":
        return "turn_limit"
    if (
        detail.get("code") == "RUNTIME_ERROR"
        and isinstance(detail.get("message"), str)
        and detail["message"].startswith("Agent tool allowlist denied: ")
    ):
        return "tool_denied"
    if (
        detail.get("code") == "RUNTIME_ERROR"
        and isinstance(detail.get("message"), str)
        and detail["message"].endswith("APIError: Incomplete model response")
    ):
        # Only the Broker can confirm a gateway stop from trusted observations.
        return "pending_gateway_stop"
    return None


def _run_in_workspace(options, question, source, working, private, *, source_build):
    if "worker_operation" in options:
        raise ValueError("Jiuwen workspace execution requires a Target")
    checked = preflight(options, source_build=source_build)
    skill_event = None
    allowed_tools = None
    if options.get("prompt_profile") in (None, "native"):
        _select_workspace_tools(source)
        allowed_tools = WORKSPACE_TOOLS
        _, skills = native.load_agent_resources(source, allowed_tools)
        skill_event = _bind_skill_instructions(source, skills)
    result = execute(
        options,
        question,
        source,
        working,
        private,
        checked,
        source_build=source_build,
        allowed_tools=allowed_tools,
        compact_observations=True,
        runs_root=private / "runs",
    )
    steps = result["steps"]
    if skill_event is not None:
        steps.append(skill_event)
    closed = _workspace_closed(steps)
    stop = _settled_stop(result["error"]) if closed else None
    if stop == "pending_gateway_stop":
        steps.append(dict(type="jiuwen_workspace_settled", reason=stop))
    elif stop is not None:
        # Runtime v2 emits the historical event. The controller normalizes it for explicit tasks.
        steps.append(dict(type=LEGACY_STOP_EVENT, reason=stop))
        result["settled_error"] = True
    result["ready_for_result"] = closed and (result["error"] is None or stop is not None)
    return result


def run_in_workspace(options, question, source, working, private):
    """Run the fixed Jiuwen Target in a prepared checkout."""
    return _run_in_workspace(options, question, source, working, private, source_build=False)


def run_source_in_workspace(options, question, source, working, private):
    """Run the candidate Jiuwen source artifact in a prepared checkout."""
    return _run_in_workspace(options, question, source, working, private, source_build=True)


def workspace_patch_stop(steps, audit, _max_calls):
    """Recognize a native generation stop corroborated by the trusted gateway."""
    if audit["violations"]:
        return None
    if not any(
        step.get("type") == "jiuwen_workspace_settled" and step.get("reason") == "pending_gateway_stop"
        for step in steps
    ):
        return None
    records = audit["records"]
    if not records or not all(record.get("usage") for record in records):
        return None
    last = records[-1]
    finish = last.get("finish_reason")
    if any(record.get("error") for record in records[:-1]):
        return None
    if (
        last.get("status_code") == 200
        and finish in ("length", "max_output_tokens")
        and last.get("error") == f"Model generation did not complete: {finish}"
    ):
        return "output_limit"
    return None


def workspace_retry(error, trace, *, usage_complete):
    """Retry only after the native process and Broker confirm settlement."""
    if usage_complete and (_settled_native_kill(error, trace) or _settled_broker_deadline(error, trace)):
        return True
    return _settled_pre_model_timeout(error, trace)


def _settled_broker_deadline(error, trace):
    """Recognize a cleaned Docker deadline kill with settled model requests."""
    if error != "Sandbox task failed or timed out" or not any(
        row.get("type") == "task_container"
        and row.get("removed") is True
        and row.get("timed_out") is True
        and row.get("exit_code") == 137
        for row in trace
    ):
        return False
    audit = next((row for row in trace if row.get("type") == "trusted_model_gateway"), {})
    records = audit.get("records") or ()
    return (
        audit.get("violations") == []
        and bool(records)
        and all(
            record.get("status_code") == 200
            and not record.get("error")
            and record.get("finish_reason") in ("stop", "tool_calls")
            for record in records
        )
    )


def _settled_pre_model_timeout(error, trace):
    try:
        native_error = json.loads(error or "")
    except ValueError:
        return False
    return (
        isinstance(native_error, dict)
        and native_error.get("code") == "TIMEOUT"
        and _settled_native_exit(trace, 124, require_empty_audit=True)
    )


def _settled_native_kill(error, trace):
    if not error or not error.startswith(
        "RuntimeError: Invalid upstream response: Expected exactly one terminal result at the end;"
    ):
        return False
    return _settled_native_exit(trace, -9)


def _lifecycle_closed(lifecycle):
    return (
        lifecycle.get("process_exited") is True
        and lifecycle.get("scope_closed") is True
        and not lifecycle.get("cleanup_error")
    )


def _settled_native_exit(trace, returncode, *, require_empty_audit=False):
    def closed_with_returncode(row):
        if row.get("type") != "process_lifecycle":
            return False
        lifecycle = row.get("lifecycle", {})
        return lifecycle.get("returncode") == returncode and _lifecycle_closed(lifecycle)

    closed = any(closed_with_returncode(row) for row in trace)
    return (
        closed
        and any(
            row.get("type") == "trusted_model_gateway"
            and row.get("violations") == []
            and (not require_empty_audit or row.get("records") == [])
            for row in trace
        )
        and any(row.get("type") == "task_container" and row.get("removed") is True for row in trace)
    )


def workspace_round_interrupted(error, trace, last):
    """Recognize a closed Jiuwen round that could not continue interactively."""
    if last.get("agent_id") != "trusted-gateway" or last.get("status_code") != 200:
        return False
    if last.get("error") or not last.get("usage"):
        return False
    try:
        native_error = json.loads(error)
    except ValueError:
        return False
    if not isinstance(native_error, dict) or native_error.get("code") != "INCOMPLETE_RUN":
        return False
    audited = any(row.get("type") == "trusted_model_gateway" and row.get("violations") == [] for row in trace)
    settled = any(
        row.get("type") == "process_lifecycle" and _lifecycle_closed(row.get("lifecycle", {})) for row in trace
    )
    if not audited or not settled:
        return False
    denied = False
    for row in trace:
        if row.get("type") != "upstream_record":
            continue
        record = row.get("record", {})
        if record.get("event_type") == "interaction.auto_denied":
            denied = True
        if (
            denied
            and record.get("event_type") == "execution.error"
            and (record.get("payload") or {}).get("code") == "round_execution_error"
        ):
            return True
    return False


def main(*, source_build=False):
    run_prepared_task(
        partial(execute, source_build=source_build),
        preflight=partial(preflight, source_build=source_build),
        error_label="JiuwenTaskSetupError",
    )


def run_source_task():
    main(source_build=True)
