# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Preparation and reopening share one diagnostic log across working directories."""

import json

import pytest

from corsi.kernel.assembly import create_run, resume_run
from tests.support.recipe import make_config, resolve


@pytest.mark.usefixtures("local_component_checks")
def test_public_preparation_resume_uses_same_log_after_cwd_change(tmp_path, monkeypatch):
    recipe = resolve(make_config(tmp_path), tmp_path)
    directory = tmp_path / "run"
    with create_run(recipe, run_dir=directory) as run:
        identity = run.run_id
        first_root = run.root_id
    path = directory / "logs/runtime.log"
    old = path.read_bytes()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    with resume_run(directory) as run:
        assert run.run_id == identity and run.root_id == first_root
    assert path.read_bytes().startswith(old)
    assert not (elsewhere / "logs").exists()
    events = [json.loads(line) for line in path.read_text().splitlines()]
    assert any(event["event"] == "preparation_reused" for event in events)
