# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""The attempt graph preserves rejected, duplicate and empty proposals."""

from types import SimpleNamespace

from corsi.kernel.state.candidates import CandidateTree


def test_attempt_tree_scopes_and_snapshot_aliases():
    events = [dict(kind="snapshot_recorded", record_id="root", snapshot=dict(snapshot_id="s0"))]
    for i, parent, child, status in [
        (0, "s0", "s1", "promoted"),
        (1, "s0", "sx", "rejected_gate"),
        (2, "s1", "s2", "promoted"),
        (3, "s1", None, "no_change"),
        (4, "s0", "sx", "failed"),
    ]:
        events.append(
            dict(
                kind="attempt_finished",
                record_id=f"a{i}:end",
                attempt_id=f"a{i}",
                parent=dict(snapshot_id=parent),
                candidate=dict(snapshot_id=child),
                status=status,
                reason="reason",
            )
        )
    tree = CandidateTree(SimpleNamespace(history=lambda: [dict(event=e) for e in events]))

    def ids(**kw):
        return [n["node_id"] for n in tree.query(**kw)]

    assert ids() == ["root", "a0", "a1", "a2", "a3", "a4"]
    assert ids(scope="ancestors", anchor="s2") == ["root", "a0"]
    assert ids(scope="parent_and_siblings", anchor="s1") == ["a0", "a1", "a4"]
    assert ids(scope="successful") == ["a0", "a2"]
    assert ids(status="no_change") == ["a3"]
    assert tree.nodes["a4"]["snapshot_id"] == tree.nodes["a1"]["snapshot_id"]
    assert tree.nodes["a3"]["parent_node_id"] == "a0"
