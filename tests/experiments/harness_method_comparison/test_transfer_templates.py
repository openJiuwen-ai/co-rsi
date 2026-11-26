# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Strict, source-tracked YAML composition independent of model credentials."""

from pathlib import Path

import pytest

from corsi.run.experiment import load_experiment
from tests.support.experiment_configs import entry, write_single_config

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("method", ["gepa", "ace", "opro", "ahe"])
@pytest.mark.parametrize(
    "source,target", [("searchqa", "nq"), ("searchqa", "triviaqa"), ("hotpotqa", "musique")]
)
def test_method_transfer_templates_are_frozen_target_evaluations(tmp_path, method, source, target):
    document = entry(target, method, "transfer")
    document["transfer_from"] = f"/work/miniagent/{source}/{method}/run"
    path = tmp_path / "transfer.yaml"
    write_single_config(path, document)
    config = load_experiment(path)["config"]
    from tests.support.experiment_configs import configuration

    baseline = configuration(target, method, "baseline")
    source_config = configuration(source, method)
    assert config["loop"]["max_attempts"] == 0
    assert config["benchmark"] == baseline["benchmark"]
    assert config["evaluation"] == baseline["evaluation"]
    assert config["agent"]["target"] == source_config["agent"]["target"]
    assert config["benchmark"]["counts"]["test"] == 2
    assert Path(config["transfer_from"]).parts[-3:] == (source, method, "run")
    assert config["transfer_resources"] == (
        ["prompt", "skill", "tool", "code", "config"] if method == "ahe" else ["prompt"]
    )
