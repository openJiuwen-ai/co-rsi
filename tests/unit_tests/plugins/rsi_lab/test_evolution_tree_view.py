# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Public tree projection preserves attempts and committed-round status."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("tree_records_test",
    Path(__file__).parents[4] / "plugins/rsi-lab/tools/rsi_lab_records.py")
records = importlib.util.module_from_spec(spec)
spec.loader.exec_module(records)


def test_tree_ancestry_duplicate_candidates_pending_and_parent_scores():
    attempts = {
        "select": dict(control=True, parent_snapshot_id="a"),
        "first": dict(parent_snapshot_id="a", candidate_snapshot_id="b", status="admitted", evolution_round="round-0"),
        "alias": dict(parent_snapshot_id="a", candidate_snapshot_id="b", status="admitted", evolution_round="round-0"),
        "next": dict(parent_snapshot_id="b", evolution_round="round-1"),
    }
    runtime = {"evolution-round:round-0:commit": dict(selected="b")}
    evaluations = [dict(evaluation_id="next:parent-val", attempt_id="next", split="val", metrics=dict(score=100)),
                   dict(evaluation_id="first:candidate-val", attempt_id="first", split="val", metrics=dict(score=52))]
    tree = records.evolution_tree_view(attempts, runtime, evaluations, [dict(snapshot_id="a")], "score")
    nodes = {n["node_id"]: n for n in tree["nodes"]}
    assert len(nodes) == 4
    assert nodes["alias"]["parent_node_id"] == "root"
    assert nodes["next"]["parent_node_id"] == "first"
    assert nodes["first"]["committed"] is True
    assert nodes["next"]["committed"] is False
    assert nodes["next"]["evaluations"] == []
    assert nodes["first"]["evaluations"][0]["metrics"]["score"] == 52
    assert tree["selected_version"] == "b"
