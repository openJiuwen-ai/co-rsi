# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Formal MiniAgent method runs with real Target and Worker containers."""

import os

import pytest
import yaml

from tests.support.jiuwenswarm_methods import run_method_source


@pytest.mark.parametrize("method", ["component_rca", "ahe", "ace", "opro"])
def test_miniagent_method_evolution_through_container_worker(tmp_path, method):
    image = os.environ.get("CORSI_MINI_CONTAINER_WORKER_IMAGE")
    if not image:
        pytest.skip("Select the current MiniAgent Task and Worker image")
    source = run_method_source(
        tmp_path / "source", "searchqa", method, image=image, target_backend="miniagent"
    )
    recipe = yaml.safe_load((source.root / "input/recipe.yaml").read_text())
    assert recipe["target"]["adapter"]["config"]["container_image"] == image
    assert recipe["worker"]["client"]["config"]["container_image"] == image
    assert source.report["selected_version"] != source.report["root_id"]
    assert source.result["final_complete"] and source.result["metrics"]["correct"] == 1
    assert source.marker.encode() in source.selected_prompt or method == "ace"
