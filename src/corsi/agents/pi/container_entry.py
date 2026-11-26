# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Run the installed Pi CLI or a verified source bundle inside a Broker Task."""

import asyncio
import json
import os
import subprocess
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from corsi.adapters.workers.agentic.cli import completion, json_events, pi_json_arguments
from corsi.agents.pi import release_identity, validate_resources
from corsi.agents.source_artifact import sha256_file
from corsi.substrate.metering.external_usage import UsageStats
from corsi.substrate.process.supervision import ProcessRun
from corsi.substrate.sandbox.payload import decode_files

NODE = "/opt/corsi-pi-node"
INSTALL = Path("/opt/corsi-pi")
CLI = Path("dist/bundle/cli.js")


def run_pinned_task():
    asyncio.run(_run_task())


def _extension_args(source, private):
    extensions, args, receipts = sorted((source / "extensions").glob("*.mjs")), [], []
    for index, extension in enumerate(extensions):
        wrapper, receipt = private / f"extension-{index}.mjs", private / f"extension-{index}.ready"
        wrapper.write_text(
            "import { writeFileSync } from 'node:fs';\n"
            f"import activate from {json.dumps(extension.as_uri())};\n"
            "export default async function (pi) {\n"
            "  const result = await activate(pi);\n"
            f"  writeFileSync({json.dumps(str(receipt))}, 'ready');\n"
            "  return result;\n}\n"
        )
        args.extend(("-e", str(wrapper)))
        receipts.append((extension.name, str(receipt)))
    if receipts:
        gate = private / "extension-gate.mjs"
        gate.write_text(
            "import { existsSync } from 'node:fs';\n"
            f"const receipts = {json.dumps(receipts)};\n"
            "export default function (pi) {\n"
            "  pi.on('input', () => {\n"
            "    if (receipts.some(([, path]) => !existsSync(path))) return { action: 'handled' };\n"
            "  });\n"
            "}\n"
        )
        args[:0] = ["-e", str(gate)]
    return args, receipts


def _stage(request, private):
    operation = request.get("worker_operation")
    if operation not in (None, "ask", "edit"):
        raise ValueError("Unsupported Pi Worker operation")
    working = Path("/tmp/task/workspace") if operation == "edit" else private / "workspace"
    working.mkdir(exist_ok=True)
    source = working if operation is not None else private / "candidate"
    source.mkdir(exist_ok=True)
    for name, data in decode_files(request["files"]).items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    args = [
        "--no-session", "--offline", "--no-approve", "--no-extensions", "--no-mcp",
        "--no-skills", "--no-prompt-templates", "--no-context-files",
    ]
    receipts = []
    if operation is None:
        validate_resources(source)
        extension_args, receipts = _extension_args(source, private)
        args += ["--append-system-prompt", str(source / "AGENTS.md"), *extension_args]
    elif operation == "ask":
        args += ["--no-tools"]
    return working, args, receipts


def _verify(expected, runtime, env, timeout):
    if expected != release_identity():
        raise ValueError("Pi Task release differs from frozen control-plane identity")
    expected_install = json.loads((INSTALL / "upstream.json").read_bytes())
    declared = json.loads((runtime / "package.json").read_bytes())
    if expected_install != expected or (declared["name"], declared["version"]) != (
        expected["package"], expected["version"],
    ):
        raise ValueError("Pi installed package differs from the frozen release")
    cli = runtime / CLI
    for command, want in (
        ([NODE, "--version"], "v" + expected["node_version"]),
        ([NODE, str(cli), "--version"], expected["version"]),
    ):
        actual = subprocess.check_output(command, env=env, text=True,
                                         timeout=min(timeout, 15), stderr=subprocess.PIPE).strip()
        if actual != want:
            raise ValueError("Pi CLI or Node version differs from the frozen release")
    return cli


async def _run_task(*, source_build=False):
    path = Path(os.environ["CORSI_TASK_REQUEST"])
    request = json.loads(path.read_bytes())
    path.unlink()
    answer, steps, error = "", [], None
    try:
        with TemporaryDirectory(prefix="corsi-pi-task-") as temp:
            private = Path(temp)
            home = private / "pi"
            home.mkdir()
            env = {
                "HOME": str(private), "PATH": "/usr/bin:/bin", "PI_CODING_AGENT_DIR": str(home),
                "PI_OFFLINE": "1", "PI_TELEMETRY": "0",
            }
            expected = request["runtime_identity"]
            runtime = INSTALL / "node_modules" / release_identity()["package"]
            if source_build:
                from corsi.agents.pi.source import checked_runtime

                if request.get("worker_operation") is not None:
                    raise ValueError("Pi source Task accepts Target calls only")
                runtime = checked_runtime(request["source_artifact"], private, INSTALL)
            cli = _verify(expected, runtime, env, request["timeout"])
            working, args, receipts = _stage(request, private)
            llm = request["config"]
            provider = dict(
                baseUrl=llm["base_url"], api="openai-completions", apiKey=llm["api_key"],
                compat=dict(supportsStore=False, supportsDeveloperRole=False,
                            supportsReasoningEffort=False, maxTokensField="max_tokens"),
                models=[dict(id=llm["model_name"], input=["text"], maxTokens=llm["max_tokens"])],
            )
            (home / "models.json").write_text(json.dumps(dict(providers=dict(corsi=provider))))
            steps.append(dict(type="runtime_identity", agent_id="pi", release=expected,
                              cli_sha256=sha256_file(cli), node_sha256=sha256_file(Path(NODE)),
                              artifact=request.get("source_artifact")))
            argv = [
                NODE, str(cli), *pi_json_arguments(llm["model_name"], "corsi"), *args,
                "--", "CO-RSI task instruction follows.\n\n" + request["question"],
            ]
            process = ProcessRun()
            stdout, stderr = await process.execute(
                argv, b"", cwd=working, env=env, timeout=request["timeout"],
                output_limit=8 * 1024 * 1024, fail_on_output_limit=True,
            )
            missing = [name for name, receipt in receipts if not Path(receipt).is_file()]
            if missing:
                raise RuntimeError("Pi extension did not activate: " + ", ".join(missing))
            events = list(json_events(stdout))
            steps.extend(dict(type="runtime_event", agent_id="pi", record=e) for e in events)
            if process.cleanup_error or not completion("pi", process.process.returncode, stdout):
                failures = [
                    row["message"].get("errorMessage") for row in events
                    if isinstance(row.get("message"), dict) and row["message"].get("errorMessage")
                ]
                detail = failures[-1] if failures else stderr.decode(errors="replace")[-1200:]
                raise RuntimeError("Pi did not complete its CLI turn: " + detail)
            final = next(row for row in reversed(events) if row["type"] == "agent_end")
            assistant = next(row for row in reversed(final["messages"]) if row["role"] == "assistant")
            answer = "".join(part["text"] for part in assistant["content"] if part["type"] == "text")
    except Exception as failure:
        error = str(failure)
    print(json.dumps(dict(output=answer, error=error, steps=steps,
                          usage=asdict(UsageStats(usage_unknown=True)))))
