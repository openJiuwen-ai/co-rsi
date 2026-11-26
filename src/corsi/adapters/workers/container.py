# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Ask and Scope-controlled edit through the Harness Broker."""

import asyncio
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from corsi.adapters.targets.harness.broker import run_task
from corsi.adapters.workers.workspace.staging import edit_scoped
from corsi.substrate.metering.external_agent_meter import external_agent_call
from corsi.substrate.metering.external_usage import UsageStats


class ContainerWorker:
    def __init__(self, *args, **options):
        super().__init__(*args, **options)
        self.records = []

    @classmethod
    def miniagent(cls, llm, config):
        worker = cls()
        worker.__dict__.update(
            name="miniagent", llm_config=llm, timeout=config["timeout"],
            container_image=config["container_image"], max_turns=config["max_turns"],
            max_calls=config.get("max_calls"), upstream_stream=config.get("upstream_stream", False),
        )
        return worker

    worker_label = "Container"

    def _record(self, operation):
        record = dict(
            usage_role="worker",
            operation=operation,
            usage=UsageStats(usage_unknown=True),
            output="",
            error=None,
            execution_completed=False,
            committed=False,
            changed_paths=[],
            written_paths=[],
        )
        self.records.append(record)
        return record

    async def _invoke(self, stage, prompt, record):
        call = external_agent_call.get()
        context = dict(run_id=call[0], task_id=call[1], execution_id=call[1]) if call else {
            "run_id": os.environ.get("CORSI_WORKER_RUN_ID", "standalone-worker"),
        }
        try:
            answer, steps, usage, error = await run_task(
                self, stage, prompt, context, worker_operation=record["operation"], worker_scope=record.get("editable_rules")
            )
        except asyncio.CancelledError as exc:
            partial = getattr(exc, "target_result", None)
            if partial is not None:
                _, steps, usage, _ = partial
                record.update(trace_events=steps, usage=usage)
            record.update(cancelled=True, error=f"{self.worker_label} Worker cancelled")
            raise
        except Exception as error:
            record["error"] = str(error)
            raise
        record.update(output=answer, trace_events=steps, usage=usage, error=error)
        if error:
            raise RuntimeError(error)
        record["execution_completed"] = True
        return answer

    async def aask(self, prompt):
        record = self._record("ask")
        with TemporaryDirectory(prefix=f"corsi-{self.name}-ask-") as temporary:
            return await self._invoke(Path(temporary), prompt, record)

    async def aedit(self, checkout_dir, instruction, scope):
        record = self._record("edit")
        return await edit_scoped(
            checkout_dir, instruction, scope, record,
            lambda stage, prompt: self._invoke(stage, prompt, record),
            lambda: [self.llm_config.get("api_key"), self.llm_config.get("base_url")],
        )
