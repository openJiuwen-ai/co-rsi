# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Invoke the SWE-bench 4.1.0 evaluator against a single pinned dataset row."""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from .scoring import DependencySetupError, ScoringError, prediction, score_report, scoring_identity
from .workspace_source import cached_dependency

EVALUATOR_VERSION = "4.1.0"
SETUP_RETRY_DELAYS = (2, 5, 15)
DEPENDENCY_REQUEST_TIMEOUT = (10, 30)
DEPENDENCY_SETUP_ERROR_PREFIX = (f"{DependencySetupError.__module__}.{DependencySetupError.__qualname__}:").encode()


def run_official_cli():
    """Reuse frozen dependencies and bound network fetches during test setup."""
    import runpy
    from types import SimpleNamespace

    import requests
    from swebench.harness.test_spec import python as test_spec

    def get_dependency(url, **kwargs):
        cached = cached_dependency(url)
        if cached is not None:
            return SimpleNamespace(status_code=200, text=cached)
        response = requests.get(url, timeout=DEPENDENCY_REQUEST_TIMEOUT, **kwargs)
        status = response.status_code
        if status in (408, 429) or 500 <= status < 600:
            # The official loader silently skips an included requirement on non-200.
            raise DependencySetupError(f"Transient HTTP {status} fetching a SWE-bench dependency")
        return response

    test_spec.requests = SimpleNamespace(get=get_dependency)
    runpy.run_module("swebench.harness.run_evaluation", run_name="__main__", alter_sys=True)


def _run_evaluation(command, directory, timeout):
    """Retry a dependency fetch only before the official scorer starts a test container."""
    deadline = time.monotonic() + timeout
    for delay in (*SETUP_RETRY_DELAYS, None):
        with (directory / "evaluator.stderr").open("w+b") as stderr:
            result = subprocess.run(
                command,
                cwd=directory,
                timeout=max(0, deadline - time.monotonic()),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=stderr,
                env={**os.environ, "PYTHONUTF8": "1"},
            )
            if result.returncode == 0:
                return
            size = stderr.seek(0, os.SEEK_END)
            stderr.seek(max(0, size - 16384))
            traceback = stderr.read().rstrip()
        last_line = traceback.rsplit(b"\n", 1)[-1]
        failed_setup_fetch = (
            not (directory / "logs" / "run_evaluation").exists()
            and b"in make_test_spec" in traceback
            and (b"in get_requirements_by_commit" in traceback or b"in get_environment_yml_by_commit" in traceback)
            and (
                last_line.startswith(
                    (
                        DEPENDENCY_SETUP_ERROR_PREFIX,
                        b"requests.exceptions.ConnectionError:",
                        b"requests.exceptions.ConnectTimeout:",
                        b"requests.exceptions.ProxyError:",
                        b"requests.exceptions.ReadTimeout:",
                        # SWE-bench 4.1.0 maps non-200 responses to this lookup error.
                        b"ValueError: Could not find requirements.txt at paths ",
                        b"ValueError: Could not find environment.yml at paths ",
                    )
                )
                or (
                    last_line.startswith(b"requests.exceptions.SSLError:")
                    and b"SSLEOFError(" in last_line
                    and b"UNEXPECTED_EOF_WHILE_READING" in last_line
                )
            )
        )
        if not failed_setup_fetch:
            # Keep the exception class without archiving URLs, request headers, or test output.
            kind = re.match(rb"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*(?=:)", last_line)
            raise subprocess.CalledProcessError(result.returncode, command, stderr=kind[0].decode() if kind else None)
        if delay is None or time.monotonic() + delay >= deadline:
            raise DependencySetupError("SWE-bench dependency download failed during test setup")
        time.sleep(delay)


def evaluate_patch(row: dict, patch: str, *, timeout: float) -> dict:
    """Grade one patch and return the official report together with its score.

    The caller supplies a trusted private dataset row. Each invocation uses
    a fresh work directory and Docker run ID. An interrupted invocation can
    leave a Docker container behind and must be investigated before retrying.
    """
    try:
        installed = version("swebench")
    except PackageNotFoundError:
        installed = None
    if installed != EVALUATOR_VERSION:
        raise ScoringError(f"Expected SWE-bench {EVALUATOR_VERSION}")
    instance_id = row["instance_id"]
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", instance_id):
        raise ScoringError("Invalid SWE-bench instance ID")
    record = prediction(instance_id, patch)
    dataset = json.dumps([row], sort_keys=True, allow_nan=False).encode("utf-8")
    identity = scoring_identity(
        record,
        dataset_digest=hashlib.sha256(dataset).hexdigest(),
        evaluator_id=f"swebench:{EVALUATOR_VERSION}",
    )
    run_id = f"corsi-{identity[:16]}-{uuid.uuid4().hex[:12]}"
    with tempfile.TemporaryDirectory(prefix="corsi-swebench-") as working:
        directory = Path(working)
        (directory / "dataset.json").write_bytes(dataset)
        (directory / "predictions.json").write_text(json.dumps([record]), encoding="utf-8")
        command = [
            sys.executable,
            "-c",
            "from adapters.benchmarks.swebench.official import run_official_cli; run_official_cli()",
            "--dataset_name",
            "./dataset.json",
            "--predictions_path",
            "./predictions.json",
            "--run_id",
            run_id,
            "--max_workers",
            "1",
            "--cache_level",
            "instance",
            "--timeout",
            str(max(1, int(timeout))),
        ]
        try:
            _run_evaluation(command, directory, timeout)
            report = json.loads((directory / f"corsi.{run_id}.json").read_text(encoding="utf-8"))
        except subprocess.CalledProcessError as exc:
            detail = f", {exc.stderr}" if exc.stderr else ""
            raise ScoringError(f"SWE-bench evaluator exited with code {exc.returncode}{detail} for {run_id}") from exc
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            raise ScoringError(f"SWE-bench did not produce a report for {run_id}") from exc

        if not isinstance(report, dict):
            raise ScoringError(f"Invalid SWE-bench report for {run_id}")
        log = directory / "logs" / "run_evaluation" / run_id / "corsi" / instance_id
        patch_apply_failed = instance_id in report.get("error_ids", []) and _patch_apply_failed(
            log / "run_instance.log"
        )
        score = score_report(instance_id, report, patch_apply_failed=patch_apply_failed)
        return {**score, "scoring_identity": identity, "run_id": run_id, "report": report}


def _patch_apply_failed(log: Path) -> bool:
    if not log.is_file():
        return False
    with log.open(encoding="utf-8", errors="replace") as lines:
        return any(line.rstrip().endswith(">>>>> Patch Apply Failed:") for line in lines)
