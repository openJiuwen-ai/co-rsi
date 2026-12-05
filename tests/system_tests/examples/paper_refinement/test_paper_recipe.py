# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Paper recipe end to end with fake judges and an offline worker (I-08)."""

import hashlib
import json
import shutil
import subprocess

import pytest
import yaml

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from tests.support.paths import PROJECT

SCENARIO = PROJECT / "examples" / "paper_refinement"


pytestmark = [pytest.mark.unit, pytest.mark.usefixtures("local_component_checks")]


def _image_ready():
    from pathlib import Path

    docker = shutil.which("docker")
    if docker is None:
        return False
    return subprocess.run(
        [str(Path(docker).absolute()), "image", "inspect", "paper-tex:min"],
        capture_output=True,
    ).returncode == 0


def config(tmp_path, attempts=1):
    value = yaml.safe_load((SCENARIO / "recipe.yaml").read_text())
    value["worker"] = dict(
        client=dict(module="tests.system_tests.examples.paper_refinement.paper_worker", name="PaperWorker"),
        provider="test",
        model_name="offline",
    )
    value["loop"]["max_attempts"] = attempts
    value["orchestrator"]["operators"]["filter"]["config"]["parameters"].update(
        cache_dir=str(tmp_path / "tex"), compile_latex=_image_ready()
    )
    value["evaluation"]["benchmark"]["config"].update(
        fake_judge={}, l1_samples=2, judge_backoff_s=0
    )
    return value


def test_recipe_one_round_end_to_end(tmp_path):
    value = config(tmp_path)
    value["evaluation"]["pairwise"]["config"] = {"l1_min_delta": 0.2}
    value["orchestrator"]["operators"]["gate"]["config"]["parameters"].update(
        l1_min_delta=0.2, accept_tie=True
    )
    recipe = normalize_recipe(value, base_dir=SCENARIO)
    with create_run(recipe, run_dir=tmp_path / "run") as run:
        result = run.run()
        root, node = run.candidates()
    assert result["reason"] == "attempt_limit" and result["usage"]["known_calls"] > 0
    assert set(node["stages"]) == {"select", "rollout", "diagnose", "optimize", "filter", "gate"}
    assert node["snapshot_id"] != root["snapshot_id"]  # the patch produced a new snapshot past L0
    reports = list((tmp_path / "run").rglob("pairwise-*.json"))
    assert node["status"] == "promoted" and node["reason"].startswith("accept:tie")
    assert result["selected_version"] == node["snapshot_id"]
    [report_path] = reports
    run_directory = tmp_path / "run"
    relative = report_path.relative_to(run_directory)
    executions = [
        json.loads(path.read_bytes())
        for path in (run_directory / "executions").rglob("request.json")
    ]
    (comparison,) = [request for request in executions if request["method"] == "compare"]
    execution_digest = hashlib.sha256(comparison["execution_id"].encode()).hexdigest()
    assert relative.parts[:-1] == ("grading-evidence", execution_digest, "paper-judge")
    assert '"raw_winner"' not in node["reason"]
    report = json.loads(report_path.read_text())
    assert report["parent_snapshot_id"] == root["snapshot_id"]
    assert report["candidate_snapshot_id"] == node["snapshot_id"]
    assert report["outcome"] == "tie"
    assert [call["order"] for call in report["calls"]] == [
        {"A": "X", "B": "Y"}, {"A": "Y", "B": "X"},
    ]
    evaluations = {e["evaluation_id"]: e for e in node["evaluations"]}
    assert evaluations["attempt-0:train"]["conditions"]["task_ids"][0].startswith("train:sections/")
    assert evaluations["attempt-0:candidate-val"]["conditions"]["task_ids"] == ["gate:paper"]
    with resume_run(tmp_path / "run") as run:
        assert run.run() == result
    assert list((tmp_path / "run").rglob("pairwise-*.json")) == reports
