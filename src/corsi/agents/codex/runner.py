# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Run a peripheral snapshot with the fixed official Codex runtime."""

import asyncio
import json
import os
import re
import shutil
import sys
import tomllib
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from corsi.agents.codex import release_identity, validate_resources
from corsi.substrate.json_io import load_json_strict
from corsi.substrate.metering.external_usage import UsageStats
from corsi.substrate.process.supervision import ProcessRun
from corsi.substrate.telemetry.log_redaction import redact


_DEFAULT_IDENTITY = object()


class CodexAdapter:
    name = "codex"

    def __init__(
        self,
        llm_config,
        *,
        timeout=300,
        container_image=None,
        model_only_network=False,
        trusted_model_gateway=False,
        upstream_stream=False,
        max_calls=11,
        allow_web_search=False,
        runtime_identity=_DEFAULT_IDENTITY,
        _isolated_task=False,
    ):
        from corsi.substrate.configuration import integer, number

        number(timeout, "timeout")
        integer(max_calls, "max_calls", 1)
        if type(allow_web_search) is not bool:
            raise ValueError("allow_web_search must be boolean")
        self.allow_web_search = allow_web_search
        if llm_config.get("model_api", "responses") != "responses":
            raise ValueError("Codex requires Responses")
        if container_image and not (
            model_only_network and trusted_model_gateway and upstream_stream
        ):
            raise ValueError("Codex container requires trusted Responses streaming")
        self.llm_config = deepcopy(llm_config)
        self.timeout, self.container_image = timeout, container_image
        self.model_only_network, self.trusted_model_gateway = (
            model_only_network,
            trusted_model_gateway,
        )
        self.upstream_stream, self.max_calls = upstream_stream, max_calls
        self.runtime_identity = (
            release_identity() if runtime_identity is _DEFAULT_IDENTITY else deepcopy(runtime_identity)
        )
        self._isolated_task = _isolated_task

    def run_task(self, materialized_dir, task_prompt, working_dir, ctx=None):
        return asyncio.run(self.arun_task(materialized_dir, task_prompt, working_dir, ctx))

    async def arun_task(self, materialized_dir, task_prompt, working_dir, ctx=None):
        if self.container_image:
            from corsi.adapters.targets.harness.broker import run_task

            return await run_task(self, materialized_dir, task_prompt, ctx)
        return await self.arun_sdk(materialized_dir, task_prompt, working_dir)

    async def arun_sdk(self, materialized_dir, task_prompt, working_dir, *, source_artifact=None):
        if materialized_dir is not None:
            validate_resources(materialized_dir)
        if not isinstance(task_prompt, str) or not task_prompt.strip():
            raise ValueError("Task prompt must be nonempty")
        working = Path(working_dir).resolve(strict=True)
        secrets = [self.llm_config.get("api_key"), self.llm_config.get("base_url")]
        usage, events, started = UsageStats(), [], monotonic()
        process = None
        try:
            with TemporaryDirectory(prefix="corsi-codex-") as temp:
                private = Path(temp)
                home = private / "codex"
                home.mkdir()
                if materialized_dir is not None:
                    stage_resources(Path(materialized_dir), working, home)
                request, env = sdk_request(
                    private, working, task_prompt, self.llm_config,
                    broker_owned=self._isolated_task, allow_web_search=self.allow_web_search,
                    trust_project=materialized_dir is not None and self._isolated_task,
                )
                request["runtime_identity"] = self.runtime_identity
                if source_artifact is not None:
                    request["source_artifact"] = source_artifact
                if materialized_dir is not None:
                    request["local_plugins"] = local_plugins(home, working)
                process = ProcessRun()
                stdout, stderr = await process.execute(
                    [sys.executable, "-I", "-B", str(Path(__file__).parent / "runtime/entry.py")],
                    json.dumps(request).encode(),
                    cwd=working,
                    env=env,
                    timeout=self.timeout,
                    output_limit=16 * 1024 * 1024,
                    fail_on_output_limit=True,
                )
                events = [load_json_strict(line) for line in stdout.splitlines() if line.strip()]
                finals = [e for e in events if e.get("type") == "codex.completed"]
                if process.process.returncode or process.cleanup_error or len(finals) != 1:
                    raise RuntimeError(
                        "Codex process/terminal protocol failed: "
                        + stderr.decode(errors="replace")[-1000:]
                    )
                final = finals[0]
                if final.get("status") != "completed" or not isinstance(final.get("output"), str):
                    raise RuntimeError(final.get("error") or "Codex did not finish")
                # Broker owns physical call count and token accounting.
                usage.usage_unknown = True
                steps = [dict(type="runtime_event", agent_id="codex", record=e) for e in events]
                return redact(final["output"], secrets), redact(steps, secrets), usage, None
        except asyncio.CancelledError:
            raise
        except Exception as error:
            usage.usage_unknown = True
            if process is not None:
                events = []
                for line in process.stdout.splitlines():
                    try:
                        events.append(load_json_strict(line))
                    except (ValueError, TypeError):
                        break
            message = f"{type(error).__name__}: {str(error) or 'Codex invocation did not complete'}"
            return (
                "",
                redact(
                    [dict(type="runtime_event", agent_id="codex", record=e) for e in events],
                    secrets,
                ),
                usage,
                redact(message, secrets),
            )
        finally:
            usage.latency_ms = round((monotonic() - started) * 1000, 3)


def validate_candidate(files, config):
    from corsi.agents.codex import REQUIRED_RESOURCES, validate_config, validate_layout

    validate_layout(files)
    for path in REQUIRED_RESOURCES:
        if path not in files:
            raise ValueError("Codex snapshot missing " + path)
    validate_config(files["config.toml"].content.decode("utf-8"))


def stage_resources(source, working, home):
    shutil.copyfile(source / "config.toml", home / "config.toml")
    for name in ("AGENTS.md", ".agents", "plugins", "skills"):
        resource = source / name
        if resource.is_dir():
            destination = working / (".agents/skills" if name == "skills" else name)
            shutil.copytree(resource, destination, dirs_exist_ok=True)
        elif resource.is_file():
            shutil.copyfile(resource, working / name)


def local_plugins(home, working):
    config = tomllib.loads((home / "config.toml").read_text())
    enabled = [name for name, entry in config.get("plugins", {}).items() if entry["enabled"]]
    if not enabled:
        return []
    marketplace = load_json_strict((working / ".agents/plugins/marketplace.json").read_bytes())
    name = marketplace["name"]
    plugin_id = r"[a-z0-9]+(?:-[a-z0-9]+)*"
    if not re.fullmatch(plugin_id, name):
        raise ValueError("Invalid local Codex marketplace name")
    available = set()
    for plugin in marketplace["plugins"]:
        source = plugin["source"]
        path = source.get("path", "")
        directory = (working / path).resolve()
        if (
            not re.fullmatch(plugin_id, plugin["name"])
            or source.get("source") != "local"
            or not path.startswith("./plugins/")
            or working / "plugins" not in directory.parents
            or not directory.is_dir()
        ):
            raise ValueError("Codex marketplace entries require local snapshot plugins")
        available.add(f'{plugin["name"]}@{name}')
    if set(enabled) - available:
        raise ValueError("Enabled Codex plugins must be declared in the snapshot marketplace")
    return enabled


def sdk_request(private, working, prompt, llm, *, broker_owned, allow_web_search=False,
                trust_project=False):
    """Keep environment and model controls outside candidate resources."""
    home = private / "codex"
    env = {
        "HOME": str(private),
        "CODEX_HOME": str(home),
        "XDG_CONFIG_HOME": str(private / "config"),
        "XDG_DATA_HOME": str(private / "data"),
        "XDG_CACHE_HOME": str(private / "cache"),
        "PATH": os.defpath,
        "CORSI_CODEX_TOKEN": llm["api_key"],
    }
    settings = {
        "model_provider": "corsi",
        "model_providers.corsi.name": "CO-RSI",
        "model_providers.corsi.base_url": llm["base_url"],
        "model_providers.corsi.env_key": "CORSI_CODEX_TOKEN",
        "model_providers.corsi.wire_api": "responses",
        "model_providers.corsi.request_max_retries": 0,
        "model_providers.corsi.stream_max_retries": 0,
        "model_providers.corsi.supports_websockets": False,
        "cli_auth_credentials_store": "file",
        "web_search": "live" if allow_web_search else "disabled",
        "shell_environment_policy.inherit": "none",
        "shell_environment_policy.set.PATH": env["PATH"],
        "features.remote_plugin": False,
        "features.apps": False,
        f"projects.{json.dumps(str(working))}.trust_level": "trusted" if trust_project else "untrusted",
    }
    if not broker_owned:
        settings["sandbox_mode"] = "read-only"
    if llm.get("reasoning_effort"):
        settings["model_reasoning_effort"] = llm["reasoning_effort"]
    return dict(
        cwd=str(working), prompt=prompt, model=llm["model_name"], broker_owned=broker_owned,
        overrides=[f"{key}={json.dumps(value)}" for key, value in settings.items()],
    ), env
