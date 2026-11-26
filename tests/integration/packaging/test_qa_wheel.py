# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Prepare each registered user QA format using an installed wheel."""

import json
import os
import subprocess

import pytest
import yaml

from tests.integration.experiments.test_user_qa_inputs import _config
from tests.support.paths import PROJECT


@pytest.mark.skipif(
    not os.environ.get("CORSI_INSTALLED_PYTHON"), reason="installed-wheel interpreter not selected"
)
@pytest.mark.parametrize("name", ("searchqa", "hotpotqa", "nq", "triviaqa", "musique"))
def test_user_qa_registration_and_sources_from_wheel(name, tmp_path):
    python = os.environ["CORSI_INSTALLED_PYTHON"]
    environment = dict(
        os.environ, PYTHONPATH="", OPENAI_API_KEY="local-fixture",
        OPENAI_BASE_URL="https://example.invalid/v1", MODEL_NAME="fixture",
    )
    environment.pop("PYTHONHOME", None)
    fixture = PROJECT / "tests/fixtures/experiment-composition/datasets/local"
    spec = yaml.safe_load((fixture / f"{name}.yaml").read_text())["benchmark"]
    lines = (fixture / spec["options"]["splits"]["test"]).read_text().splitlines()
    config = _config(tmp_path, name, spec["scoring"], dict(test=[json.loads(line) for line in lines]))
    # The published CLI prepares an external configuration without a source checkout.
    directory = tmp_path / "example"
    command = subprocess.run(
        [python, "-m", "corsi", "prepare", "--config", str(config), "--output", str(directory),
         "--offline", "--format", "json"],
        cwd=tmp_path, env=environment, text=True, capture_output=True, timeout=60,
    )
    assert command.returncode == 0, command.stdout + command.stderr
    manifest = json.loads((directory / "input/dataset/manifest.json").read_text())
    assert manifest["members"] == {"test": ["test-0", "test-1"]}
    assert manifest["scoring"] == spec["scoring"]
    checked = subprocess.run(
        [python, "-c", """
from importlib import import_module
from importlib.metadata import files
import sys
import corsi
from corsi.adapters.benchmarks.registry import benchmark

name, scoring = sys.argv[1:]
assert 'site-packages' in corsi.__file__
registered = benchmark(name)
assert registered.local_module
assert getattr(import_module(registered.local_module), registered.graders[scoring])
source = registered.definition()
assert source['benchmark'].lower() == name
if name in ('nq', 'triviaqa'):
    assert source['input_format'].startswith('MRQA v2')
assert any(str(path).endswith('licenses/Third_Party_Open_Source_Software_Notice.txt')
           for path in files('corsi'))
""", name, spec["scoring"]],
        cwd=tmp_path, env=environment, text=True, capture_output=True, timeout=30,
    )
    assert checked.returncode == 0, checked.stdout + checked.stderr
