# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Minimal runtime self-check; temporary evidence survives uncertain cleanup."""

import os
import shutil
import tempfile
import time
from pathlib import Path

from corsi.kernel.execution.process_scope import ProcessProbe
from corsi.kernel.execution.supervisor import ProcessExecutor, read
from corsi.substrate.evaluation.evaluator import ExecutionUncertain

SCOPE_TIMEOUT = 5
CLEANUP_TIMEOUT = 5


class ScopeCheck:
    @staticmethod
    def wait(started):
        Path(started).touch()
        time.sleep(60)


def scope_self_check(*, cancelled=lambda: False):
    if cancelled():
        raise InterruptedError("Preflight cancelled before process launch")
    import sys

    if not (3, 11) <= sys.version_info[:2] < (3, 14):
        raise RuntimeError("Runtime requires Python >=3.11,<3.14")
    probe = ProcessProbe() if os.name != "nt" else None
    root = Path(tempfile.mkdtemp(prefix="corsi-scope-"))
    executor = ProcessExecutor(root)
    observed = []
    started = root / "worker-started"

    def stop_after_observation():
        if cancelled():
            return True
        owners = list(root.glob("*/owner.json"))
        if owners and started.exists():
            row = read(owners[0])
            if probe is None:
                from corsi.substrate.process.supervision import process_alive

                if process_alive(row["pid"]):
                    observed.append(True)
                    return True
                return False
            sample = probe.observe({row["pid"]})
            if sample["complete"] and any(not p["zombie"] for p in sample["members"]):
                observed.append(sample)
                return True
        return False

    try:
        executor.execute(
            "self-check",
            dict(module=__name__, name="ScopeCheck"),
            "wait",
            [str(started)],
            timeout=SCOPE_TIMEOUT,
            cancelled=stop_after_observation,
        )
        executor.reconcile()
        if not observed and not cancelled():
            raise ExecutionUncertain("Self-check did not observe its live process range")
        evidence = dict(
            backend=probe.backend if probe else "windows_job",
            observed_live=True,
            terminated=True,
            reaped=True,
        )
        if cancelled():
            raise InterruptedError("Preflight cancelled; scope termination confirmed")
    except ExecutionUncertain:
        raise ExecutionUncertain(f"Self-check termination unconfirmed; evidence: {root}") from None
    except BaseException:
        executor.reconcile()
        shutil.rmtree(root)
        raise
    else:
        shutil.rmtree(root)
        return evidence
