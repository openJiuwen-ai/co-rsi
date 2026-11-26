# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Run the official DSH SDK only inside a Broker-owned task."""

import hashlib
import json
import os
import subprocess
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

from corsi.agents.dsh import release_identity, validate_resources
from corsi.substrate.metering.external_usage import UsageStats
from corsi.substrate.sandbox.payload import decode_files


def bundled_runtime():
    from deepseek_harness_runtime import resolve_bundled_launch_args

    return resolve_bundled_launch_args(mode="exe")[0]


def verify_installation(expected, runtime, env, timeout):
    if expected != release_identity():
        raise ValueError("DSH Task release differs from the frozen control-plane identity")
    for package, key in (
        ("deepseek-harness-sdk", "sdk_version"), ("deepseek-harness-runtime-bin", "runtime_version"),
    ):
        if version(package) != expected[key]:
            raise ValueError(f"DSH installed {package} differs from the frozen release")
    reported = subprocess.check_output(
        [runtime, "--version"], env=env, timeout=min(timeout, 15), text=True,
        stderr=subprocess.PIPE,
    ).strip()
    if reported != expected["version"]:
        raise ValueError("DSH executable version differs from the frozen release")


def run_pinned_task():
    _run_task()


def _plugin_entry(plugin, directory, index):
    """Make successful Cordis activation observable before admitting a prompt."""
    module = json.dumps(plugin.as_uri())
    receipt = directory / f"plugin-{index}.ready"
    wrapper = directory / f"plugin-{index}.mjs"
    wrapper.write_text(
        f"import {{apply as install}} from {module};\n"
        f"export * from {module};\n"
        "import {writeFileSync} from 'node:fs';\n"
        "export async function apply(ctx, config) {\n"
        "  const cleanup = await install(ctx, config);\n"
        f"  writeFileSync({json.dumps(str(receipt))}, 'ready');\n"
        "  return cleanup;\n"
        "}\n"
    )
    return dict(id=f"corsi-local-{index}", name=str(wrapper)), receipt


def _stage(request, private):
    operation = request.get("worker_operation")
    if operation not in (None, "ask", "edit"):
        raise ValueError("Unsupported DSH Worker operation")
    working = Path("/tmp/task/workspace") if operation == "edit" else private / "workspace"
    working.mkdir(exist_ok=True)
    source = private / "candidate" if operation is None else working
    source.mkdir(exist_ok=True)
    for name, data in decode_files(request["files"]).items():
        dest = source / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    # The official profile otherwise attaches a second copy of the local
    # session log and package inventory to each upstream inference request.
    rows = [dict(id=plugin, disabled=True) for plugin in (
        "session-log-deepseek", "plugin-package-inventory-deepseek",
    )]
    receipts = {}
    if operation == "ask":
        rows.append(dict(id="persistent-bash", disabled=True))
    if operation is None:
        validate_resources(source)
        instructions = source / "instructions.mjs"
        instructions.write_text(
            "export const inject = ['systemPrompt'];\n"
            "export function apply(ctx) { ctx.systemPrompt.section({name: 'corsi-instructions', "
            "order: 190, interpolate: false, text: "
            + json.dumps((source / "AGENTS.md").read_text()) + "}); }\n"
        )
        plugins = [instructions, *sorted((source / "plugins").glob("*.mjs"))]
        entries = []
        for index, plugin in enumerate(plugins):
            entry, receipt = _plugin_entry(plugin, private, index)
            entries.append(entry)
            receipts[plugin.relative_to(source).as_posix()] = receipt
        rows.append(dict(insert=entries))
    patch = private / "runtime.patch.yml"
    patch.write_text(json.dumps(rows))
    return working, patch, receipts


def _run_task(*, source_build=False):
    path = Path(os.environ["CORSI_TASK_REQUEST"])
    request = json.loads(path.read_bytes())
    path.unlink()
    output, steps, error = "", [], None
    try:
        with TemporaryDirectory(prefix="corsi-dsh-task-") as temp:
            private = Path(temp)
            home = private / "dsh"
            home.mkdir()
            env = {
                "HOME": str(private), "DSH_HOME": str(home), "PATH": "/usr/bin:/bin",
                "DSH_TELEMETRY_MODE": "off", "DSH_PRIMARY_RUNTIME": "",
            }
            expected = request["runtime_identity"]
            if source_build:
                from corsi.agents.dsh.source import checked_runtime

                runtime = checked_runtime(request["source_artifact"], private)
            else:
                runtime = bundled_runtime()
            verify_installation(expected, runtime, env, request["timeout"])
            working, patch, receipts = _stage(request, private)
            # The official SDK inherits os.environ. Replace it before importing
            # the SDK and giving the runtime access to candidate JavaScript.
            os.environ.clear()
            os.environ.update(env)
            from deepseek_harness import DeepSeekHarness

            llm = request["config"]
            with Path(runtime).open("rb") as executable:
                runtime_digest = hashlib.file_digest(executable, "sha256").hexdigest()
            steps.append(dict(type="runtime_identity", agent_id="dsh", release=expected,
                              launcher_sha256=runtime_digest, artifact=request.get("source_artifact")))
            with DeepSeekHarness(
                dsh_bin=runtime, dsh_home=str(home), cwd=str(working), runtime_cwd=str(working),
                profile="sdk-minimal", patches=(str(patch),),
                base_url=llm["base_url"], api_key=llm["api_key"], model=llm["model_name"],
                max_tokens=llm["max_tokens"], reasoning_effort=llm.get("reasoning_effort"),
                request_timeout_seconds=request["timeout"],
            ) as harness:
                missing = [name for name, path in receipts.items() if not path.is_file()]
                if missing:
                    raise RuntimeError("DSH plugin did not activate: " + ", ".join(missing))
                result = harness.run(
                    "CO-RSI task instruction follows.\n\n" + request["question"],
                    session_id="corsi-task",
                )
            steps.extend(dict(type="runtime_event", agent_id="dsh", record=event)
                         for event in result.events)
            if result.finish_reason != "completed":
                raise RuntimeError(f"DSH turn ended with {result.finish_reason}: {result.final_response}")
            output = result.final_response
    except Exception as failure:
        error = str(failure)
    print(json.dumps(dict(output=output, error=error, steps=steps,
                          usage=asdict(UsageStats(usage_unknown=True)))))
