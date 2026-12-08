# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Persistent state probes whose counters are independent of the configuration archive."""

import json
from pathlib import Path

from corsi.contracts.models import DiagnosisReport
from corsi.substrate.configuration import fields


class Remembering:
    retry_safe = False

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        result = fields(config, dict(label="original"), ("log",))
        result["log"] = str((Path(base_dir) / result["log"]).resolve())
        return result

    def __init__(self, log, label="original"):
        self.log, self.label = Path(log), label

    def remember(self, ctx):
        state = Path(ctx.config["component_state_dir"]) / "counter.txt"
        count = int(state.read_text()) + 1 if state.exists() else 1
        state.write_text(str(count))
        with self.log.open("a") as stream:
            stream.write(
                json.dumps(
                    dict(
                        call=ctx.call_id,
                        count=count,
                        label=self.label,
                        implementation=type(self).__name__,
                        directory=str(state.parent),
                    )
                )
                + "\n"
            )
        return count


class RememberingDiagnose(Remembering):
    def diagnose(self, parent, rollout, ctx):
        self.remember(ctx)
        return DiagnosisReport(parent.snapshot_id, "Use the existing candidate")


class RememberingOptimize(Remembering):
    def optimize(self, candidate, diagnosis, ctx):
        count = self.remember(ctx)
        candidate.write_bytes("solver.py", f"def solve():\n    return 1  # {self.label} {count}\n".encode())


class ReplacementOptimize(RememberingOptimize):
    pass
