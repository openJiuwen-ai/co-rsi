# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Default operators, usage recording and persistent recovery with an offline model."""

import json
import os
import subprocess
import sys

import pytest

from tests.support.operator_pipeline import make_kernel


@pytest.mark.parametrize("point", ["optimize:result", "promotion:committed"])
def test_default_pipeline_crash_resume_reuses_model_output_and_usage(tmp_path, point):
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
        timeout=30,
    )
    assert process.returncode == 79, process.stderr
    kernel, root = make_kernel(tmp_path)
    result = kernel.run(root)
    assert len(result["versions"]) == 2 and result["usage"]["known_tokens"] == 30
    assert len((tmp_path / "model.jsonl").read_text().splitlines()) == 1
