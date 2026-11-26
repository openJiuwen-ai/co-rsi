# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Paper recipe end to end with fake judges and an offline worker (I-08)."""

import shutil
import subprocess

import pytest
import yaml

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from tests.support.paths import PROJECT

SCENARIO = PROJECT / "examples" / "paper_refinement"


pytestmark = pytest.mark.unit


def _image_ready():
    return (
        bool(shutil.which("docker"))
        and subprocess.run(
            ["docker", "image", "inspect", "paper-tex:min"], capture_output=True
        ).returncode
        == 0
    )


def config(tmp_path, attempts=1):
    value = yaml.safe_load((SCENARIO / "recipe.yaml").read_text())
    value["worker"] = dict(
        client=dict(module="tests.support.paper_worker", name="PaperWorker"),
        provider="test",
        model_name="offline",
    )
    value["loop"]["max_attempts"] = attempts
    value["orchestrator"]["operators"]["filter"]["config"].update(
        cache_dir=str(tmp_path / "tex"), compile=_image_ready()
    )
    value["evaluation"]["benchmark"]["config"].update(
        fake_judge={}, l1_samples=2, judge_backoff_s=0
    )
    return value


def test_recipe_one_round_end_to_end(tmp_path):
    recipe = normalize_recipe(config(tmp_path), base_dir=SCENARIO)
    with create_run(recipe, run_dir=tmp_path / "run") as run:
        result = run.run()
        root, node = run.candidates()
    assert result["reason"] == "attempt_limit" and result["usage"]["known_calls"] > 0
    assert set(node["stages"]) == {"select", "rollout", "diagnose", "optimize", "filter", "gate"}
    assert node["snapshot_id"] != root["snapshot_id"]  # the patch produced a new snapshot past L0
    # the length-biased fake judge scores the equal-length edit the same: strict composite gain is required
    assert node["status"] == "rejected_gate" and node["reason"].startswith("reject:composite")
    assert (
        '"l2": "skipped"' in node["reason"]
    )  # L1 already rejected: the pairwise port made no Judge call
    assert not list((tmp_path / "run").rglob("pairwise-*.json"))
    assert result["selected_version"] == run.root_id
    evaluations = {e["evaluation_id"]: e for e in node["evaluations"]}
    assert evaluations["attempt-0:train"]["conditions"]["task_ids"][0].startswith("train:sections/")
    assert evaluations["attempt-0:candidate-val"]["conditions"]["task_ids"] == ["gate:paper"]
    with resume_run(tmp_path / "run") as run:
        assert run.run() == result
