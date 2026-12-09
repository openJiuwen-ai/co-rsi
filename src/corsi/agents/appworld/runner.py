# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Supervise a private world and the selected LiteAgent candidate together."""

import asyncio
import json
import secrets
import shutil
import time
import uuid
from pathlib import Path
from tempfile import mkdtemp
from urllib.parse import urljoin

import httpx

from adapters.benchmarks.appworld import session
from adapters.benchmarks.appworld.data import VERSION
from corsi.adapters.benchmarks.pinned_data import digest
from corsi.agents.liteagent.runner import LiteAgentAdapter
from corsi.agents.liteagent.runtime.process import _environment
from corsi.substrate.process.supervision import ExecutionUncertain, ProcessRun
from corsi.substrate.storage._archive_storage import read_regular
from corsi.substrate.storage.archive import Archive


class AppWorldAdapter(LiteAgentAdapter):
    name = "appworld"

    def __init__(
        self,
        llm_config,
        *,
        appworld_python,
        max_interactions=1000,
        max_api_calls_per_interaction=1000,
        code_timeout=60,
        tool_output_chars=32000,
        **options,
    ):
        super().__init__(llm_config, **options)
        self.python = appworld_python
        self.world_options = dict(
            max_interactions=max_interactions,
            max_api_calls_per_interaction=max_api_calls_per_interaction,
            code_timeout=code_timeout,
            output_chars=tool_output_chars,
        )

    async def run_host(self, materialized_dir, task_prompt, working_dir, ctx):
        request = dict(
            ctx["appworld"],
            **self.world_options,
            version=VERSION,
            execute_token=secrets.token_urlsafe(32),
            control_token=secrets.token_urlsafe(32),
        )
        deadline = min(time.time() + self.timeout, ctx.get("deadline", float("inf")))
        remaining = deadline - time.time()
        if remaining <= 0:
            raise TimeoutError("AppWorld deadline expired before startup")
        world_root = Path(mkdtemp(prefix="corsi-appworld-world-"))
        request["root"] = str(world_root)
        process, buffer = ProcessRun(), bytearray()
        ready = asyncio.get_running_loop().create_future()

        def receive(chunk):
            buffer.extend(chunk)
            if b"\n" in buffer and not ready.done():
                try:
                    ready.set_result(json.loads(buffer.split(b"\n", 1)[0]))
                except ValueError as exc:
                    ready.set_exception(exc)

        running = asyncio.create_task(
            process.execute(
                [self.python, "-I", "-B", str(Path(session.__file__).resolve())],
                json.dumps(request).encode(),
                cwd=working_dir,
                env=_environment(),
                timeout=remaining,
                output_limit=1024 * 1024,
                fail_on_output_limit=True,
                on_stdout=receive,
            )
        )
        result = None
        try:
            done, _ = await asyncio.wait((ready, running), timeout=remaining, return_when=asyncio.FIRST_COMPLETED)
            if running in done:
                await running
                raise RuntimeError("AppWorld process exited before becoming ready")
            if not ready.done():
                raise TimeoutError("AppWorld startup timed out")
            endpoint = ready.result()["endpoint"]
            settings = dict(
                endpoint=endpoint,
                token=request["execute_token"],
                timeout=min(self.world_options["code_timeout"] + 5, deadline - time.time()),
            )
            (Path(working_dir) / ".appworld-session.json").write_text(json.dumps(settings), encoding="utf-8")
            prompt = task_prompt + (
                "\n\nCall appworld_execute with Python code. State persists between calls. "
                "Start with print(apis.api_docs.show_app_descriptions()), then inspect app/API docs. "
                "Use apis.supervisor.complete_task when finished. Final text is not the task result."
            )
            result = await super().run_host(materialized_dir, prompt, working_dir, dict(ctx, deadline=deadline))
            answer, trace, usage, error = result
            # AppWorld grades database state, including an unfinished task at the
            # interaction limit. LiteAgent's text-only completion requirement does
            # not apply; all actual model/tool/infrastructure failures still stop.
            if error and error != "llm_error: model returned no final answer text":
                return result
            async with httpx.AsyncClient(timeout=max(0.001, deadline - time.time()), trust_env=False) as client:
                response = await client.post(
                    urljoin(endpoint, "/finish"),
                    json={},
                    headers={
                        "Authorization": "Bearer " + request["control_token"],
                    },
                )
                response.raise_for_status()
                exported = response.json()
            await running
            if process.process.returncode != 0:
                raise RuntimeError("AppWorld did not close successfully")
            state = read_regular(world_root, exported["state_archive"])
            if digest(state) != exported["sha256"]:
                raise ValueError("AppWorld state export changed")
            archive = Archive(Path(ctx["appworld"]["directory"]) / "target-outputs", ctx["run_id"])
            ref = archive.write_artifact(f"{uuid.uuid4().hex}.tar.gz", state)
            ref = dict(ref, path="target-outputs/" + ref["path"])
            return (
                json.dumps(dict(identity=request["identity"], conditions_id=request["conditions_id"], state=ref)),
                trace,
                usage,
                None,
            )
        except Exception as exc:
            if result is not None:
                # Preserve settled model usage even when the world/scorer fails.
                answer, trace, usage, _ = result
                return "", trace, usage, f"AppWorldInfrastructureError: {type(exc).__name__}"
            raise
        finally:
            if not running.done():
                running.cancel()
            try:
                await running
            except asyncio.CancelledError:
                pass
            except ExecutionUncertain:
                raise
            except Exception:
                # An already observed service failure must not overwrite model usage.
                pass
            # ProcessRun propagates ExecutionUncertain if cleanup cannot be proved.
            ready.cancel()
            if process.process is None or process.state["scope_closed"]:
                shutil.rmtree(world_root)
            else:
                raise ExecutionUncertain(f"AppWorld environment cleanup unconfirmed: {world_root}")
