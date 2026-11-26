# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""One public Recipe proves independent generation, scoring and crash recovery."""

import json

import pytest
import yaml

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from tests.support.paths import PROJECT


@pytest.mark.usefixtures("local_component_checks")
@pytest.mark.parametrize("boundary", ["batch:generated", "batch:scored", "promotion:committed"])
def test_batch_generates_before_scoring_and_resumes_per_candidate(
    recipe_config, tmp_path, boundary
):
    config = recipe_config
    overlay = yaml.safe_load((PROJECT / "library/recipes/opro.yaml").read_text())
    config["orchestrator"] = overlay["orchestrator"]
    config["loop"].update(overlay["loop"], max_attempts=1)
    config["orchestrator"]["config"]["candidate_count"] = 3
    path = "prompts/system.md"
    seed = tmp_path / "seed" / path
    seed.parent.mkdir(parents=True)
    seed.write_text("Keep interfaces")
    config["target"]["include"] = [path]
    config["scope"]["editable"] = [path]
    config["target"]["adapter"] = dict(module="tests.support.method_operators", name="Target")
    config["worker"]["client"] = dict(module="tests.support.batch_operators", name="Model")
    directory = tmp_path / "run"

    def checkpoint(label):
        if label == "batch:generated":
            calls = [
                json.loads(line)
                for line in (directory / "target-calls.jsonl").read_text().splitlines()
            ]
            assert len(calls) == 2  # baseline Gate and parent Train; no candidate execution yet
        if label == boundary:
            raise RuntimeError("stop batch")

    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=directory) as run:
        root_id = run.root_id
        run._kernel.checkpoint = checkpoint
        with pytest.raises(RuntimeError, match="stop batch"):
            run.run()
    before = (tmp_path / "model.jsonl").read_text().splitlines()
    assert len(before) == 4  # one shared diagnosis plus three independent mutation calls
    mutation_messages = [json.loads(line) for line in before[1:]]
    assert mutation_messages[0] == mutation_messages[1] == mutation_messages[2]
    payload = json.loads(mutation_messages[0][1]["content"])
    scored = json.loads(payload["feedback"]["history_results"][0]["response"]["content"])
    assert scored["proposals"] == []  # initial score 0 is below the default 0.1 floor
    assert scored["evidence_seed"] == 42
    assert len(json.loads(scored["evidence"])) == 1  # train has only one task
    assert json.loads(scored["evidence"])[0]["output"] == 0
    with resume_run(directory) as run:
        result = run.run()
        nodes = run.candidates()[1:]
        assert [n["status"] for n in nodes] == ["promoted", "failed", "rejected_gate"]
        assert [n["slot"] for n in nodes] == [0, 1, 2]
        assert all(n["parent_snapshot_id"] == root_id for n in nodes)
        scores = run._kernel.journal.get("batch-0:scores")["reports"]
        assert len(scores) == 2
    assert (tmp_path / "model.jsonl").read_text().splitlines() == before
    store = SnapshotStore(directory, FileRules(lambda _: True, "batch-test"))
    assert store.load(result["selected_version"]).files[path].content == b"Check edge cases"
    with resume_run(directory) as run:
        assert run.run() == result
    assert (tmp_path / "model.jsonl").read_text().splitlines() == before
