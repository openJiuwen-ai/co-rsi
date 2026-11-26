# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Execute compiled Codex candidates through the existing Broker gateway."""

from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, time

from corsi.adapters.targets.harness.broker import run_task
from corsi.agents.codex import materialize_benchmark
from corsi.agents.codex.runner import CodexAdapter
from corsi.agents.codex.source import CORE_FILE
from corsi.agents.codex.source.build import candidate_artifact
from corsi.substrate.evaluation.evaluator import ExecutionUncertain
from corsi.substrate.metering.external_usage import UsageStats


class CodexSourceAdapter(CodexAdapter):
    name = "codex-source"

    def __init__(self, llm_config, *, source_environment, source_build_identity, **options):
        super().__init__(llm_config, **options)
        if not self.container_image:
            raise ValueError("Codex source Target requires a Broker Task image")
        self.source_environment = source_environment
        self.source_build_identity = source_build_identity

    async def arun_task(self, materialized_dir, task_prompt, working_dir, ctx=None):
        root = Path(materialized_dir)
        started = monotonic()
        timeout = min(self.timeout, (ctx or {}).get("deadline", float("inf")) - time())
        try:
            artifact = await candidate_artifact(
                self.source_environment, self.source_build_identity, CORE_FILE,
                (root / CORE_FILE).read_bytes(), timeout=timeout,
            )
            remaining = timeout - (monotonic() - started)
            if remaining <= 0:
                raise TimeoutError("Codex source build exhausted the task deadline")
        except ExecutionUncertain:
            raise
        except (OSError, ValueError, RuntimeError) as error:
            return "", [], UsageStats(usage_unknown=True), str(error)
        with TemporaryDirectory(prefix="corsi-source-target-") as temporary:
            peripherals = materialize_benchmark(Path(temporary) / "peripherals")
            return await run_task(
                self, peripherals, task_prompt, ctx, source_artifact=artifact,
                remaining_timeout=remaining,
            )
