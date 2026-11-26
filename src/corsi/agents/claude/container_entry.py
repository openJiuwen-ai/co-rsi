# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Run only the pinned Claude CLI packaged with the official SDK."""

import asyncio
import json
import os
import subprocess
from dataclasses import asdict, is_dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from corsi.agents.claude import bundled_cli, release_identity, validate_resources
from corsi.agents.source_artifact import sha256_file
from corsi.substrate.metering.external_usage import UsageStats
from corsi.substrate.sandbox.payload import decode_files


def _cli(expected, env, timeout):
    if expected != release_identity():
        raise ValueError("Claude Code Task release differs from frozen control-plane identity")
    cli = bundled_cli(expected)
    reported = subprocess.check_output(
        [str(cli), "--version"], env=env, timeout=min(timeout, 15), text=True,
        stderr=subprocess.PIPE,
    ).split()
    if not reported or reported[0] != expected["cli_version"]:
        raise ValueError("Bundled Claude Code CLI differs from frozen release")
    return cli


def _stage(request, private):
    operation = request.get("worker_operation")
    if operation not in (None, "ask", "edit"):
        raise ValueError("Unsupported Claude Worker operation")
    working = Path("/tmp/task/workspace") if operation == "edit" else private / "workspace"
    working.mkdir(exist_ok=True)
    source = private / "candidate" if operation is None else working
    source.mkdir(exist_ok=True)
    for name, data in decode_files(request["files"]).items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    if operation is not None:
        return working, "", {}, operation
    skills = validate_resources(source)
    return working, (source / "AGENTS.md").read_text(), {
        source / "plugins" / plugin: names for plugin, names in skills.items()
    }, None


async def _query(request, working, instructions, plugins, operation, cli, steps):
    from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient, ResultMessage

    skills = sorted(name for names in plugins.values() for name in names)
    tools = [] if operation == "ask" else ["Read", "Edit", "Write", "Bash"]
    options = ClaudeAgentOptions(
        cli_path=cli, cwd=working, model=request["config"]["model_name"],
        system_prompt=instructions or "Complete the CO-RSI task.",
        setting_sources=[], strict_mcp_config=True, permission_mode="dontAsk",
        tools=tools + (["Skill"] if skills else []), allowed_tools=tools,
        skills=skills or None,
        plugins=[dict(type="local", path=str(path)) for path in sorted(plugins)],
        extra_args={"no-session-persistence": None},
    )
    async with ClaudeSDKClient(options) as client:
        info = await client.get_server_info()
        commands = {command["name"] for command in (info or {}).get("commands", [])}
        if missing := set(skills) - commands:
            raise ValueError("Claude Code did not load local Skills: " + ", ".join(sorted(missing)))
        steps.append(dict(type="extension_inventory", agent_id="claude", skills=skills))
        await client.query("CO-RSI task instruction follows.\n\n" + request["question"])
        async for event in client.receive_response():
            if is_dataclass(event):
                steps.append(dict(type="runtime_event", agent_id="claude",
                                  record=dict(type=type(event).__name__, **asdict(event))))
            if isinstance(event, ResultMessage):
                if event.is_error or event.subtype != "success" or event.result is None:
                    raise RuntimeError("Claude Code task failed: " + (event.result or event.subtype))
                return event.result
    raise RuntimeError("Claude Code SDK stream ended without a terminal result")


async def _run_task():
    path = Path(os.environ["CORSI_TASK_REQUEST"])
    request = json.loads(path.read_bytes())
    path.unlink()
    answer, steps, error = "", [], None
    try:
        with TemporaryDirectory(prefix="corsi-claude-task-") as temp:
            private = Path(temp)
            config_dir = private / "state"
            config_dir.mkdir()
            llm = request["config"]
            env = {
                "HOME": str(private), "CLAUDE_CONFIG_DIR": str(config_dir), "PATH": "/usr/bin:/bin",
                "ANTHROPIC_API_KEY": llm["api_key"],
                "ANTHROPIC_BASE_URL": llm["base_url"].removesuffix("/v1"),
                "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
                "DISABLE_AUTOUPDATER": "1",
                "CLAUDE_CODE_MAX_OUTPUT_TOKENS": str(llm["max_tokens"]),
            }
            expected = request["runtime_identity"]
            cli = _cli(expected, env, request["timeout"])
            working, instructions, plugins, operation = _stage(request, private)
            # The SDK merges options.env into its parent environment.
            os.environ.clear()
            os.environ.update(env)
            steps.append(dict(type="runtime_identity", agent_id="claude", release=expected,
                              cli_sha256=sha256_file(cli)))
            async with asyncio.timeout(request["timeout"]):
                answer = await _query(request, working, instructions, plugins, operation, cli, steps)
    except Exception as failure:
        error = str(failure) or type(failure).__name__
    print(json.dumps(dict(output=answer, error=error, steps=steps,
                          usage=asdict(UsageStats(usage_unknown=True)))))


def run_pinned_task():
    asyncio.run(_run_task())
