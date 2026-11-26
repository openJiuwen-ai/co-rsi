# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Target adapter for CO-RSI's built-in MiniAgent."""

import asyncio
from copy import deepcopy
from pathlib import Path
from time import perf_counter, time

from corsi.adapters.shared.request_options import validate_execution_options
from corsi.substrate.metering.external_usage import UsageStats, collect_usage
from corsi.substrate.sandbox.workspace_paths import checked_directory
from corsi.substrate.telemetry.log_redaction import redact


def _validate_resources(read, paths):
    from io import StringIO

    import yaml

    from corsi.agents.components import validate_agent
    from corsi.agents.miniagent.resources.runtime.workspace import (
        RESERVED_RAILS, parse_role, selected_tools, skill_description,
    )

    required = {"components.yaml", "agent.yaml", "runtime/agent.py",
                *(f"rails/{name}.py" for name in RESERVED_RAILS)}
    missing = required - paths
    if missing:
        raise ValueError(f"Candidate missing required resource: {sorted(missing)[0]}")
    try:
        config = validate_agent(read("agent.yaml"))
        selected_tools(read, paths, config.get("tools", []))
        rails = config.get("rails", [])
        if RESERVED_RAILS.intersection(rails):
            raise ValueError("Agent configuration cannot explicitly select built-in Rails")
        required = {config.get("prompts", {}).get("system", "prompts/system.md")}
        required.update(f"rails/{name}.py" for name in rails)
        required.update(f"sub_agents/{name}.md" for name in config.get("sub_agents", []))
        required.update(f"skills/{name}/SKILL.md" for name in config.get("skills", []))
        if missing := required - paths:
            raise ValueError(f"Candidate missing selected MiniAgent resource: {sorted(missing)[0]}")
        for path in sorted(paths):
            parts = path.split("/")
            if len(parts) == 3 and parts[0] == "skills" and parts[2] == "SKILL.md":
                skill_description(StringIO(read(path).decode("utf-8")), parts[1])
            if len(parts) == 2 and parts[0] == "sub_agents" and path.endswith(".md"):
                parse_role(read(path).decode("utf-8"), Path(path).stem)
    except yaml.YAMLError as exc:
        raise ValueError("Invalid MiniAgent resource YAML") from exc


def validate_candidate(files, config):
    _validate_resources(lambda path: files[path].content, files.keys())


def validate_directory(root):
    from corsi.agents.miniagent.resources.runtime.workspace import resource_path

    root = Path(root)
    paths = {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}
    _validate_resources(lambda path: resource_path(root, path).read_bytes(), paths)


class MiniAgentAdapter:
    name = "miniagent"

    def __init__(
        self,
        llm_config,
        *,
        max_turns=3,
        timeout=120,
        container_image=None,
        enable_file_tools=False,
        model_only_network=False,
        trusted_model_gateway=False,
        upstream_stream=False,
        max_calls=None,
        broker_owned=False,
        web=None,
        on_event=None,
    ):
        validate_execution_options(llm_config, max_turns, timeout)
        self.llm_config = deepcopy(dict(llm_config))
        self.max_turns = max_turns
        self.timeout = timeout
        self.container_image = container_image
        self.enable_file_tools = enable_file_tools
        self.model_only_network = model_only_network
        self.trusted_model_gateway = trusted_model_gateway
        self.upstream_stream = upstream_stream
        self.max_calls = max_calls
        self.broker_owned = broker_owned
        self.web = deepcopy(web) if web else {}
        self.on_event = on_event
        if max_calls is not None and (
            type(max_calls) is not int or max_calls <= 0
        ):
            raise ValueError("max_calls must be a positive integer")
        if type(upstream_stream) is not bool or (upstream_stream and not trusted_model_gateway):
            raise ValueError("Target upstream streaming requires the trusted gateway")
        if type(trusted_model_gateway) is not bool or (
            trusted_model_gateway
            and container_image and not model_only_network
        ):
            raise ValueError("Container trusted gateway requires model-only networking")
        if type(enable_file_tools) is not bool or type(model_only_network) is not bool:
            raise ValueError("Task tool/network options must be boolean")
        if model_only_network and not container_image:
            raise ValueError("Model-only networking requires a task container")

    def run_task(self, materialized_dir, task_prompt, working_dir, ctx=None):
        """Synchronous entry; callers with an event loop use arun_task."""
        return asyncio.run(self.arun_task(materialized_dir, task_prompt, working_dir, ctx))

    async def arun_task(self, materialized_dir, task_prompt, working_dir, ctx=None):
        if self.container_image:
            from corsi.adapters.targets.harness.broker import run_task

            return await run_task(self, materialized_dir, task_prompt, ctx)
        usage = UsageStats()
        started = perf_counter()
        execution_started = False
        secrets = [self.llm_config.get("api_key"), self.llm_config.get("base_url")]
        try:
            from corsi.agents.miniagent import RESOURCES
            from corsi.agents.miniagent._execution import execute_candidate

            candidate_path = RESOURCES if materialized_dir is None else Path(materialized_dir)
            candidate = checked_directory(candidate_path)
            working = Path(working_dir).resolve(strict=True)
            if not candidate.is_dir() or not working.is_dir():
                raise ValueError("Candidate and task workspace must be directories")
            if candidate == working or candidate in working.parents or working in candidate.parents:
                raise ValueError("Candidate and task workspace must be separate trees")
            if not isinstance(task_prompt, str) or not task_prompt.strip():
                raise ValueError("Task prompt must be non-empty")
            validate_directory(candidate)
            timeout = self.timeout
            if ctx and ctx.get("deadline") is not None:
                timeout = min(timeout, ctx["deadline"] - time())
                if timeout <= 0:
                    raise TimeoutError("MiniAgent execution deadline reached before dispatch")
            execution_started = True
            result = await execute_candidate(
                candidate, task_prompt, working,
                dict(llm=self.llm_config, web=self.web, max_turns=self.max_turns,
                     max_calls=self.max_calls, timeout=timeout, upstream_stream=self.upstream_stream),
                enable_file_tools=self.enable_file_tools, broker_owned=self.broker_owned, on_event=self.on_event,
            )
            answer, steps, usage, error = _receipt(result)
            return answer, steps, usage, error
        except asyncio.CancelledError as exc:
            result = getattr(exc, "agent_result", None)
            answer, steps, usage, _ = _receipt(result) if result else ("", [], UsageStats(), None)
            usage.usage_unknown = True
            exc.target_result = (answer, steps, usage, "CancelledError: caller cancelled Target")
            raise
        except Exception as exc:
            from corsi.substrate.evaluation.evaluator import ExecutionUncertain

            if isinstance(exc, ExecutionUncertain):
                raise
            usage.usage_unknown |= execution_started
            return "", [], usage, redact(f"{type(exc).__name__}: {exc}", secrets)
        finally:
            usage.latency_ms = round((perf_counter() - started) * 1000, 3)


def _receipt(result):
    calls = result.audit.get("records", [])
    usage = collect_usage(calls) if calls else UsageStats(usage_unknown=True)
    if any(record.get("error") and record.get("terminal_usage") is False for record in calls):
        usage.usage_unknown = True
    steps = [
        {"type": "message", "agent_id": "miniagent", "message": message}
        for message in result.messages
    ]
    steps.extend({"type": "runtime_event", "agent_id": "miniagent", "record": event}
                 for event in result.trace_events)
    steps.extend({"type": "model_usage", "agent_id": "trusted-gateway", **record} for record in calls)
    if result.audit:
        steps.append({"type": "trusted_model_gateway", **result.audit})
    return result.output, steps, usage, result.error_message
