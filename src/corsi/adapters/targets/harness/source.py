# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Build and evaluate only the selected Node Harness source snapshot."""

from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, time

from corsi.adapters.targets.harness.broker import run_task
from corsi.substrate.evaluation.evaluator import ExecutionUncertain
from corsi.substrate.metering.external_usage import UsageStats


class SourceArtifactTarget:

    def __init__(self, llm_config, *, source_environment, source_build_identity, **options):
        super().__init__(llm_config, **options)
        self.source_environment = source_environment
        self.source_build_identity = source_build_identity

    async def arun_task(self, materialized_dir, task_prompt, working_dir, ctx=None):
        started = monotonic()
        timeout = min(self.timeout, (ctx or {}).get("deadline", float("inf")) - time())
        try:
            artifact = await self.candidate_artifact(
                Path(self.source_environment), self.source_build_identity,
                (Path(materialized_dir) / self.core_file).read_bytes(), timeout,
            )
            remaining = timeout - (monotonic() - started)
            if remaining <= 0:
                raise TimeoutError(f"{self.name} build exhausted the task deadline")
        except ExecutionUncertain:
            raise
        except (OSError, ValueError, RuntimeError) as error:
            return "", [], UsageStats(usage_unknown=True), str(error)
        with TemporaryDirectory(prefix=f"corsi-{self.name}-peripherals-") as temporary:
            peripherals = self.materialize_peripherals(Path(temporary) / "peripherals")
            return await run_task(
                self, peripherals, task_prompt, ctx, source_artifact=artifact,
                remaining_timeout=remaining,
            )


# Frozen DSH/Pi Recipes and external adapters retain the original import.
NodeSourceTarget = SourceArtifactTarget
