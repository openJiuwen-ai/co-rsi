# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""One full OPRO search proves rejected-history reuse and best-candidate return."""

import json

import pytest
import yaml

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from tests.support.paths import PROJECT


@pytest.mark.usefixtures("direct_evaluation")
def test_opro_search_retains_scored_rejections_and_reuses_finished_run(recipe_config, tmp_path):
    config = recipe_config
    overlay = yaml.safe_load((PROJECT / "library/recipes/opro.yaml").read_text())
    config["orchestrator"]["operators"] = {
        k: v for k, v in overlay["orchestrator"]["operators"].items() if k != "score"
    }
    config["orchestrator"]["operators"]["diagnose"]["config"]["score_threshold"] = 0
    config["loop"].update(overlay["loop"], max_attempts=3)
    path = "prompts/system.md"
    source = tmp_path / "seed" / path
    source.parent.mkdir(parents=True)
    source.write_text("Keep interfaces")
    config["target"]["include"] = [path]
    config["scope"]["editable"] = [path]
    config["target"]["adapter"] = dict(module="tests.support.method_operators", name="Target")
    config["worker"]["client"] = dict(module="tests.support.opro_search", name="Model")
    directory = tmp_path / "run"
    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=directory) as run:
        result = run.run()
        nodes = run.candidates()
        assert [n["status"] for n in nodes] == [
            "root",
            "rejected_gate",
            "promoted",
            "rejected_gate",
        ]
        assert [n["parent_node_id"] for n in nodes] == [None, "root", "root", "attempt-1"]
        assert [n["node_id"] for n in run.candidates(scope="successful")] == ["attempt-1"]
        for node in nodes[1:]:
            assert any(
                e["purpose"] == "train" and e["snapshot_id"] == node["snapshot_id"]
                for e in node["evaluations"]
            )
            assert "diagnose" in node["stages"] and node["artifacts"]
    messages = [json.loads(line) for line in (tmp_path / "model.jsonl").read_text().splitlines()]
    mutations = [
        json.loads(m[1]["content"])
        for m in messages
        if "rollout" not in json.loads(m[1]["content"])
    ]
    second_history = json.loads(
        mutations[1]["feedback"]["history_results"][0]["response"]["content"]
    )
    assert any(
        p["status"] == "rejected_gate" and p["files"][path] == "Try a different strategy"
        for p in second_history["proposals"]
    )
    third_history = json.loads(
        mutations[2]["feedback"]["history_results"][0]["response"]["content"]
    )
    assert third_history["proposals"][-1]["score"] == 1
    store = SnapshotStore(directory, FileRules(lambda _: True, "test"))
    assert store.load(result["selected_version"]).files[path].content == b"Check edge cases"
    with resume_run(directory) as run:
        assert run.run() == result
        assert run.candidates() == nodes
    assert len((tmp_path / "model.jsonl").read_text().splitlines()) == 6

    from corsi.checkpoint.branch import create

    branch_log = tmp_path / "branch-model.jsonl"
    branch_log.write_text("".join(json.dumps(message) + "\n" for message in messages[:2]))
    output = tmp_path / "continued"
    create(
        directory, output,
        selection=dict(source_run_id=result["run_id"], checkpoint_id="round:1"),
        overrides={"worker": {"client": {"config": {"log": str(branch_log)}}}},
    )
    directory.rename(tmp_path / "moved")
    with resume_run(output) as run:
        assert run.run()["selected_version"] == result["selected_version"]
        started = run._kernel.archive.query(kind="attempt_started")
        assert [event["event"]["attempt_id"] for event in started] == ["attempt-1", "attempt-2"]
    replay = [json.loads(line) for line in branch_log.read_text().splitlines()]
    branch_mutation = json.loads(replay[3][1]["content"])
    branch_proposals = json.loads(
        branch_mutation["feedback"]["history_results"][0]["response"]["content"]
    )
    assert branch_proposals == second_history
