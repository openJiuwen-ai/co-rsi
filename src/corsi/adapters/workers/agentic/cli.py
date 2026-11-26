# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""CLI protocols for external coding Agents, independent of a benchmark."""

import json
import os
import re
import subprocess
from pathlib import Path

COMMANDS = dict(workswarm="jiuwenswarm-process", codex="codex", pi="pi")
BASE_ENV = (
    "PATH",
    "HOME",
    "USERPROFILE",
    "SYSTEMROOT",
    "WINDIR",
    "COMSPEC",
    "PATHEXT",
    "TEMP",
    "TMP",
    "TMPDIR",
    "LANG",
    "LC_ALL",
)


def normalize_agent(config):
    from corsi.substrate.configuration import fields, text

    agent = fields(
        config,
        dict(backend="workswarm", command="", args=[], model="", provider="", env=[], stdin=False),
    )
    if agent["backend"] not in (*COMMANDS, "command"):
        raise ValueError("Unknown Agent backend")
    for key in ("command", "model", "provider"):
        if not isinstance(agent[key], str):
            raise ValueError(f"agent.{key} requires text")
        if agent[key] and not agent[key].strip():
            raise ValueError(f"agent.{key} cannot contain only whitespace")
    if type(agent["stdin"]) is not bool:
        raise ValueError("agent.stdin requires boolean")
    for key in ("args", "env"):
        if not isinstance(agent[key], list) or any(not isinstance(v, str) for v in agent[key]):
            raise ValueError(f"agent.{key} requires a string list")
    if any(not name.isidentifier() for name in agent["env"]):
        raise ValueError("agent.env accepts environment variable names, not values")
    placeholders = {
        "workspace",
        "state_dir",
        "prompt_file",
        "prompt",
        "session_id",
        "model",
        "provider",
    }
    if any(set(re.findall(r"\{([a-z_]+)\}", arg)) - placeholders for arg in agent["args"]):
        raise ValueError("Unknown Agent argument placeholder")
    if any(
        re.match(r"^--(?:api-key|password|token|authorization)(?:=|$)", arg, re.I)
        for arg in agent["args"]
    ):
        raise ValueError(
            "Pass credentials through agent.env or Agent configuration, not CLI arguments"
        )
    if agent["backend"] == "command":
        text(agent["command"], "agent.command")
        if not agent["stdin"] and not any(
            "{prompt_file}" in a or "{prompt}" in a for a in agent["args"]
        ):
            raise ValueError("Custom command must receive {prompt_file}, {prompt}, or stdin")
    elif agent["stdin"]:
        raise ValueError("stdin is controlled by the built-in backend protocol")
    elif agent["provider"] and agent["backend"] != "pi":
        raise ValueError("provider is a Pi option; configure other providers in the Agent or args")
    if agent["backend"] == "pi" and agent["provider"] and not agent["model"]:
        raise ValueError("Pi provider requires model")
    return agent


def pi_json_arguments(model="", provider="", *, session_dir=None, session_id=None):
    """The shared Pi single-shot JSON CLI protocol."""
    argv = ["--print", "--mode", "json"]
    if session_dir is not None:
        argv += ["--session-dir", str(session_dir), "--session-id", session_id]
    if model:
        argv += ["--model", model]
    if provider:
        argv += ["--provider", provider]
    return argv


def json_events(output):
    for line in output.splitlines() if isinstance(output, (str, bytes)) else output:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            yield event


def launch(agent, workspace, state, prompt_file, session_id, *, trusted_dirs=()):
    values = dict(
        workspace=str(workspace),
        state_dir=str(state),
        prompt_file=str(prompt_file),
        session_id=session_id,
        model=agent["model"],
        provider=agent["provider"],
        prompt=prompt_file.read_text(encoding="utf-8"),
    )
    args = []
    for argument in agent["args"]:
        for name, value in values.items():
            argument = argument.replace("{" + name + "}", value)
        args.append(argument)
    backend = agent["backend"]
    argv = [agent["command"] or COMMANDS.get(backend, ""), *args]
    stdin = None
    if backend == "workswarm":
        project_dir = state / "project"
        project_dir.mkdir(exist_ok=True)
        argv += [
            "--_prompt-file",
            str(prompt_file),
            "--session",
            session_id,
            "--cwd",
            str(state),
            "--project-dir",
            str(project_dir),
            "--trusted-dir",
            str(workspace),
            "--mode",
            "code",
        ]
        for directory in trusted_dirs:
            argv += ["--trusted-dir", str(directory)]
        if agent["model"]:
            argv += ["--model", agent["model"]]
    elif backend == "codex":
        argv += [
            "exec",
            "--json",
            "--sandbox",
            "workspace-write",
            "--cd",
            str(workspace),
            "--skip-git-repo-check",
            "--config",
            'approval_policy="never"',
            "--output-last-message",
            str(state / "last-message.txt"),
        ]
        if agent["model"]:
            argv += ["--model", agent["model"]]
        argv += ["-"]
        stdin = values["prompt"]
    elif backend == "pi":
        argv += pi_json_arguments(agent["model"], agent["provider"],
                                  session_dir=state / "sessions", session_id=session_id)
        argv += ["--", "Read " + str(prompt_file) + " and complete the source delivery task in it."]
    elif agent["stdin"]:
        stdin = values["prompt"]
    return dict(argv=argv, stdin=stdin, cwd=str(state if backend == "workswarm" else workspace))
def completion(backend, code, output):
    """Exit status is delivery status, never a correctness or performance claim."""
    if code != 0:
        return False
    if backend in ("codex", "pi"):
        events = []
        failed = False
        for event in json_events(output):
            events.append(event.get("type"))
            message = event.get("message", {})
            if isinstance(message, dict) and message.get("stopReason") in ("error", "aborted"):
                failed = True
        if backend == "codex":
            return "turn.completed" in events and not any(
                t in events for t in ("turn.failed", "error")
            )
        return "agent_end" in events and not failed and "error" not in events
    return True


class AgentCommand:
    """Run inside a nested ProcessExecutor worker and inherit its process group.

    The existing supervisor bounds execution and kills the CLI's entire group,
    including on parent death and after a successful leader leaves children.
    """

    def run(self, request):
        outer_scopes = request.get("outer_scopes")
        if outer_scopes:
            from corsi.kernel.execution.process_scope import admission, register

            directory = Path(outer_scopes)
            with admission(directory):
                register(directory, os.getpgrp(), source="nested-agent")
        env = {
            name: os.environ[name] for name in (*BASE_ENV, *request["env"]) if name in os.environ
        }
        with Path(request["log"]).open("wb") as stream:
            process = subprocess.Popen(
                request["argv"],
                cwd=request["workspace"],
                env=env,
                stdin=subprocess.PIPE if request["stdin"] is not None else subprocess.DEVNULL,
                stdout=stream,
                stderr=subprocess.STDOUT,
            )
            process.communicate(None if request["stdin"] is None else request["stdin"].encode())
        return dict(code=process.returncode)

