# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Dispatch Agent Worker calls and return checked workspace and usage records."""

import asyncio
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from corsi.adapters.shared.backends import create_worker
from corsi.adapters.shared.native_options import native_llm, native_options, normalize_native
from corsi.adapters.shared.worker_options import (
    JIUWEN_WORKER_IMAGE,
    jiuwen_worker_execution,
    normalize_worker,
    operation_config,
)
from corsi.adapters.workers.workspace.staging import ScopeSpec, scope_guard, tree
from corsi.agents.registry import harness
from corsi.compatibility import renamed_keywords
from corsi.contracts.models import validate_relative_path
from corsi.substrate.configuration import text
from corsi.substrate.metering.external_usage import usage_is_complete


class AgentClient:
    implementation_dependencies = (normalize_worker, operation_config)
    metering = "external"
    usage_protocol = "corsi.external-agent.v1"
    retry_safe = False

    @staticmethod
    def configured_operations(config):
        return config["operations"]

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        backend = config.get("backend", "miniagent")
        selected = harness(backend)
        broker_worker = bool(config.get("container_image")) and selected.broker_worker
        if backend == "jiuwenswarm":
            declared = config.get("worker_execution")
            execution = jiuwen_worker_execution(
                declared,
                local=not config.get("container_image") and any(
                    config.get(key) is not None
                    for key in ("environment", "source_dir", "python_executable")
                ),
            )
            config = dict(config, worker_execution=execution)
            broker_worker = execution == "broker"
            if broker_worker and declared is None:
                if config.get("container_image") is None:
                    config["container_image"] = JIUWEN_WORKER_IMAGE
            if broker_worker and not config.get("container_image"):
                raise ValueError("JiuwenSwarm Broker Worker requires a container_image")
            if broker_worker and config.get("prompt_profile") not in (None, "native"):
                raise ValueError("JiuwenSwarm Worker requires its trusted native profile")
            if broker_worker and "prompt_profile_identity" in config:
                raise ValueError("Target prompt_profile_identity is not a Worker option")
        if broker_worker:
            if any(config.get(key) is not None for key in ("environment", "source_dir", "python_executable")):
                raise ValueError("Container Worker cannot use host runtime paths")
            if backend != "miniagent":
                config = dict(config, model_only_network=True, trusted_model_gateway=True)
        if not broker_worker and any(
            key in config
            for key in (
                "container_image",
                "enable_file_tools",
                "model_only_network",
                "trusted_model_gateway",
                "prompt_profile",
                "prompt_profile_identity",
            )
        ):
            raise ValueError("Task container isolation is not a Worker option")
        if config.get("enable_file_tools") or selected.worker is None:
            raise ValueError("Selected Harness does not provide a Worker")
        if any(key in config for key in selected.task_options):
            raise ValueError("Task-only options are not Worker options")
        result = normalize_worker(config, lambda options: normalize_native(options, base_dir))
        if backend == "codex" and result["allow_web_search"]:
            raise ValueError("Codex Worker requires disabled web search")
        return result

    def __init__(self, **config):
        self.config = self.normalize_config(config, base_dir=Path.cwd())

    @renamed_keywords(surface="scope")
    async def invoke(
        self,
        *,
        messages=None,
        operation="ask",
        instruction=None,
        files=None,
        editable=None,
        scope=None,
    ):
        if instruction is None:
            if not isinstance(messages, list):
                raise ValueError("Agent invocation requires an instruction")
            instruction = "\n".join(message["content"] for message in messages)
        text(instruction, "instruction")
        config = operation_config(self.config, operation)
        # Managed preflight runs supervised subprocesses through a synchronous
        # CLI API. Keep it outside this Worker's active asyncio event loop.
        llm = await asyncio.to_thread(native_llm, config)
        scope_options = dict(scope=scope) if scope is not None else {}
        if (
            config.get("upstream_stream") and not config.get("container_image")
            and config["backend"] != "miniagent"
        ):
            from corsi.adapters.workers.streaming import worker_gateway

            external = not harness(config["backend"]).model_api
            gateway_llm = dict(llm)
            if "reasoning_effort" in config:
                gateway_llm["reasoning_effort"] = config["reasoning_effort"]
            cancelled = None
            with worker_gateway(
                gateway_llm,
                config.get("max_calls", config["max_turns"]),
                config["timeout"],
                downstream_sse=external,
            ) as (routed, audit):
                if external:
                    routed = {
                        key: routed[key]
                        for key in ("api_key", "base_url", "model_name", "max_tokens")
                    }
                try:
                    result = await self._invoke_worker(
                        routed, operation, instruction, files, editable, **scope_options
                    )
                except asyncio.CancelledError as exc:
                    cancelled = exc
                    result = getattr(exc, "agent_result", None) or dict(
                        output="",
                        files={},
                        error="Agent invocation cancelled",
                        records=[],
                        agent_usage={},
                    )
            # The loopback context has now settled already-dispatched requests.
            # Never substitute the native summary, including on cancellation.
            from corsi.substrate.metering.external_usage import collect_usage
            from corsi.substrate.telemetry.log_redaction import redact

            usage = collect_usage(audit["records"])
            executed = bool(result["records"]) and all(
                r.get("execution_completed")
                and not r.get("error")
                and (operation != "edit" or r.get("committed"))
                for r in result["records"]
            )
            clean_gateway = not audit.get("violations") and all(
                not r.get("error") for r in audit["records"]
            )
            result["agent_usage"].update(
                usage=dict(input_tokens=usage.prompt_tokens, output_tokens=usage.completion_tokens),
                model=llm["model_name"],
                call_count=usage.llm_calls,
                complete=cancelled is None
                and result.get("error") is None
                and executed
                and clean_gateway
                and usage_is_complete(usage),
            )
            result["upstream_gateway"] = audit
            result = redact(result, [llm.get("api_key"), llm.get("base_url")])
            if cancelled is not None:
                cancelled.agent_result = result
                raise cancelled
            return result
        return await self._invoke_worker(
            llm, operation, instruction, files, editable, **scope_options
        )

    async def _invoke_worker(self, llm, operation, instruction, files, editable, scope=None):
        config = operation_config(self.config, operation)
        backend = config["backend"]
        if backend == "miniagent" and config.get("container_image"):
            from corsi.adapters.workers.container import ContainerWorker

            worker = ContainerWorker.miniagent(dict(llm, model_api=config["model_api"]), config)
        else:
            options = native_options(config)
            if "worker_execution" in config:
                options["worker_execution"] = config["worker_execution"]
            worker = create_worker(llm, backend, **options)
        output, changed, error, cancelled = "", {}, None, None
        try:
            if operation == "ask":
                output = await worker.aask(instruction)
            elif operation == "edit":
                if (
                    not isinstance(files, dict)
                    or not isinstance(editable, list)
                    or not editable
                    or any(not isinstance(p, str) for p in editable)
                    or len(set(editable)) != len(editable)
                ):
                    raise ValueError("Invalid Agent edit scope")
                for path in editable:
                    validate_relative_path(path)
                permissions = ScopeSpec(editable, [], []) if scope is None else ScopeSpec(**scope)
                if permissions.editable_globs != editable:
                    raise ValueError("Worker editable scope differs from its trusted Scope")
                guard = scope_guard(permissions)
                with TemporaryDirectory(prefix="corsi-native-client-") as temporary:
                    root = Path(temporary)
                    for name, content in files.items():
                        validate_relative_path(name)
                        if not isinstance(content, bytes):
                            raise ValueError("Agent files must be bytes")
                        path = root / name
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(content)
                    if tree(root) != files:
                        raise ValueError("Agent file aliases are not supported")
                    if scope is None:
                        permissions.readonly_globs = sorted(
                            p for p in files if guard.resolve(p) != "editable"
                        )
                    elif any(guard.resolve(p) not in ("editable", "readonly") for p in files):
                        raise ValueError("Worker received an invisible resource")
                    await worker.aedit(root, instruction, permissions)
                    output = worker.records[-1]["output"] if worker.records else ""
                    changed = tree(root)
            else:
                raise ValueError("Unknown native Agent operation")
        except asyncio.CancelledError as exc:
            cancelled, error = exc, "Agent invocation cancelled"
        except Exception:
            error = "Native Agent operation failed; inspect redacted worker records"
        records = worker.records
        usages = [record["usage"] for record in records]
        complete = (
            bool(usages) and error is None and all(usage_is_complete(usage) for usage in usages)
        )
        complete = complete and all(
            record.get("execution_completed")
            and not record.get("error")
            and (operation != "edit" or record.get("committed"))
            for record in records
        )
        result = dict(
            output=output,
            files=changed if error is None else {},
            error=error,
            records=[dict(record, usage=asdict(record["usage"])) for record in records],
            agent_usage=dict(
                usage=dict(
                    input_tokens=sum(u.prompt_tokens for u in usages),
                    output_tokens=sum(u.completion_tokens for u in usages),
                ),
                complete=complete,
                call_count=sum(u.llm_calls for u in usages),
                model=llm["model_name"],
            ),
        )
        for record in records:
            for step in record.get("trace_events", []):
                if step.get("type") == "task_container":
                    result["sandbox"] = dict(step, cleanup_confirmed=step["removed"])
                elif step.get("type") == "trusted_model_gateway":
                    result["upstream_gateway"] = step
        if cancelled is not None:
            cancelled.agent_result = result
            raise cancelled
        return result
