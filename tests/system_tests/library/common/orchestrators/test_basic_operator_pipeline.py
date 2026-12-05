# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Default Recipe crosses real evaluation, mutation, metering and Gate."""

import json
from pathlib import Path

import pytest

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder
from corsi.substrate.evaluation.evaluator import AdapterError
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from tests.support.recipe_components import Target


@pytest.mark.usefixtures("local_component_checks")
def test_default_pipeline_records_model_usage_and_promotes_failure_scored_reports(
    recipe_config, tmp_path
):
    recipe_config["target"]["adapter"] = {"module": __name__, "name": "FailureTarget"}
    recipe_config["evaluation"]["repetitions"] = 2
    directory = tmp_path / "run"
    recipe = normalize_recipe(recipe_config, base_dir=tmp_path)
    with create_run(recipe, run_dir=directory) as run:
        result = run.run()
        archive = run._kernel.archive
        assert run._kernel.journal.get("attempt-0:pairwise") is None
    assert len(result["versions"]) == 2 and result["selected_version"] == result["versions"][-1]
    assert result["usage"]["known_tokens"] == 30
    evaluations = [
        (row["event"]["evaluation_id"], row["event"]["purpose"])
        for row in archive.query(kind="evaluation_recorded")
    ]
    assert evaluations == [
        ("baseline", "val"),
        ("attempt-0:train", "train"),
        ("attempt-0:parent-val", "val"),
        ("attempt-0:candidate-val", "val"),
    ]
    target_log = directory / "target-calls.log"
    calls = target_log.read_text().splitlines()
    assert calls == ["val", "val", "train", "train", "val", "val", "val", "val"]
    report = EvaluationRecorder(archive).load("baseline")[-1]["report"]
    assert report["complete"] and report["coverage"] == 0.5
    assert report["failure_scored"] == 1
    child = EvaluationRecorder(archive).load("attempt-0:candidate-val")[-1]["report"]
    assert child["complete"] and child["coverage"] == 0
    assert child["failure_scored"] == child["planned"] == 2
    assert child["metrics"] == {"score": 0.0}
    assert result["attempts"][0]["terminal"]["event"]["status"] == "promoted"
    model_log = (tmp_path / "model.jsonl").read_text().splitlines()
    assert len(model_log) == 1
    artifacts = list((archive.directory / "executions").glob("*/artifacts/*.json"))
    named = {p.stem for p in artifacts if not p.stem.startswith("model-")}
    assert named == {"mutation-input", "mutation-response"}
    requests = [p for p in artifacts if p.stem.startswith("model-") and p.stem.endswith("-request")]
    responses = [
        p for p in artifacts if p.stem.startswith("model-") and p.stem.endswith("-response")
    ]
    assert len(artifacts) == 4 and len(requests) == len(responses) == 1
    assert requests[0].stem.removesuffix("-request") == responses[0].stem.removesuffix("-response")
    assert json.loads(requests[0].read_text())["messages"] == json.loads(model_log[0])
    assert json.loads(responses[0].read_text())["content"]
    recorded = {
        ref["path"]
        for record in archive.history()
        for ref in record["event"].get("artifacts", [])
    }
    assert all(
        str(p.relative_to(archive.directory)) in recorded for p in requests + responses
    )
    with resume_run(directory) as resumed:
        assert resumed.run() == result
    assert target_log.read_text().splitlines() == calls
    assert (tmp_path / "model.jsonl").read_text().splitlines() == model_log

class FailureTarget(Target):
    def execute(self, snapshot_id, task, *, timeout):
        directory = Path(self.runtime["directory"])
        with (directory / "target-calls.log").open("a") as stream:
            stream.write(task.split + "\n")
        store = SnapshotStore(directory, FileRules(lambda _: True, "test"), create=False)
        source = store.load(snapshot_id).files["solver.py"].content
        if task.repetition == 1 or b"# optimized" in source:
            raise AdapterError("offline facility unavailable", retryable=False)
        return dict(status="completed", output=0, elapsed=0.01)
