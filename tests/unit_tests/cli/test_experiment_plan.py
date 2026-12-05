# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Strict, source-tracked YAML composition independent of model credentials."""

import io
import json
from contextlib import redirect_stderr, redirect_stdout

import pytest

from corsi.cli import main
from tests.unit_tests.run.experiment_configurations import write_config

pytestmark = pytest.mark.unit


def test_plan_is_model_free_and_legacy_prepare_is_removed(tmp_path):
    path = write_config(tmp_path / "searchqa.yaml")
    stdout, stderr = io.StringIO(), io.StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        code = main(["agent", "plan", "--config", str(path), "--format", "json"])
    assert code == 0, stderr.getvalue()
    result = json.loads(stdout.getvalue())
    assert result["model_calls"] == 0 and result["config"]["benchmark"]["use"] == "searchqa"
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        code = main(
            [
                "agent",
                "prepare",
                "--config",
                str(path),
                "--scenario",
                "aime",
                "--output",
                str(tmp_path / "out"),
            ]
        )
    assert code == 2 and not (tmp_path / "out").exists()
