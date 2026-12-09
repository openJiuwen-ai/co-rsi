# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Default operators, usage recording and persistent recovery with an offline model."""

import json
import os
import subprocess
import sys

from tests.support.operator_pipeline import make_kernel


def crash_at(tmp_path, point):
    process = subprocess.run(
        [
            sys.executable,
            "-m",
            "tests.support.operator_pipeline",
            str(tmp_path),
            json.dumps(dict(crash=point)),
        ],
        env=dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path)),
        capture_output=True,
        text=True,
        # This covers cold worker startup as well as the crash checkpoint.
        timeout=180,
    )
    assert process.returncode == 79, process.stderr


def test_default_pipeline_crash_resume_reuses_model_output_and_usage(tmp_path):
    model_log = tmp_path / "model.jsonl"
    crash_at(tmp_path, "optimize:result")
    before = model_log.read_bytes()
    assert len(before.splitlines()) == 1
    kernel, _ = make_kernel(tmp_path)
    assert kernel.journal.get("attempt-0:optimize") is None
    assert kernel.archive.get("attempt-0:terminal") is None

    crash_at(tmp_path, "promotion:committed")
    assert model_log.read_bytes() == before
    kernel, root = make_kernel(tmp_path)
    terminal = kernel.archive.get("attempt-0:terminal")["event"]
    assert terminal["status"] == "promoted"
    assert kernel.journal.get("run:finished") is None

    result = kernel.run(root)
    assert len(result["versions"]) == 2 and result["usage"]["known_tokens"] == 30
    assert model_log.read_bytes() == before
