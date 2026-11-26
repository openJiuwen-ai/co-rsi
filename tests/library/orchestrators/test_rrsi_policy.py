# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""RRSI decisions use measured costs, accepted trajectories and explicit units."""

import copy
import json

import pytest

from corsi.contracts.models import OperatorContext
from library._rrsi import directives, edit_budget, validate_edits
from library.operators.gate.rrsi_gate import RRSIGate
from library.orchestrators.rrsi import normalize_search
from tests.support.rrsi_policy_fixtures import config, report


def test_official_round_schedule_and_independent_edit_validation():
    assert [edit_budget(t, 4, 1, 4) for t in range(4)] == [4, 4, 3, 2]
    assert edit_budget(0, 1, 1, 4) == 4
    feedback = dict(edit_budget=1, components={"prompt": ["prompts/**"]}, untried=["prompt"])
    e = dict(
        component="prompt",
        hypothesis="a single general instruction",
        operation=dict(op="replace", path="prompts/system.md", old_text="a", new_text="b"),
    )
    assert validate_edits([e], feedback) == [e]
    with pytest.raises(ValueError, match="budget"):
        validate_edits([e, e], feedback)
    with pytest.raises(ValueError, match="Unknown"):
        validate_edits([dict(e, component="skill")], feedback)


@pytest.mark.parametrize(
    "override",
    [
        {"noise_band": float("nan")},
        {"min_edits": 5, "max_edits": 2},
        {"score_min": 1, "score_max": 1},
        {"exploration_slots": 3},
        {"structural_components": ["memory"]},
        {"components": {"prompt": ["../secret"]}},
        {"beta0": True},
        {"feedback_scope": "test"},
        {"candidates_per_round": 3},
    ],
)
def test_bad_policy_configuration_fails_before_calls(override):
    raw = dict(algorithm="rrsi", feedback_scope="val_aggregates")
    raw.update(override)
    with pytest.raises(ValueError):
        normalize_search(raw, 8)


def test_normalization_owns_inputs():
    raw = dict(algorithm="rrsi", feedback_scope="val_aggregates")
    before = copy.deepcopy(raw)
    normalized = normalize_search(raw, 8)
    normalized["components"]["prompt"].append("other")
    assert raw == before


def test_exploration_and_pruning_use_measured_evidence_only():
    c = config(stall_window=1, components={"prompt": ["prompts/**"], "skill": ["skills/**"]})
    edits = [
        dict(round=0, component="prompt", delta_score=0, won=False),
        dict(round=0, component="skill", delta_score=None, won=False),
    ]
    d = directives(1, 4, [0.8, 0.8], edits, 0.02, c)
    assert d["stalled"] and d["untried"] == ["skill"] and d["prune"] == ["prompt"]
    assert d["winning_components"] == []


def test_novelty_is_unique_and_never_awarded_again_after_a_winner():
    c = config(
        w_s=0, w_c=1, w_n=1, components={"skill": ["skills/**"]}, structural_components=["skill"]
    )
    parent = report(snapshot_id="parent")
    candidate = report(snapshot_id="candidate")
    screen = dict(
        schema="corsi.rrsi.screen.v1",
        parent_id="parent",
        candidate_id="candidate",
        components=["skill"],
    )
    state = dict(config=c, incumbent_id="parent", best_score=0.8, delta=0.02, winning_components=[])

    def decide():
        ctx = OperatorContext(
            call_id="test",
            config=dict(
                primary_metric="score",
                direction="maximize",
                rrsi_state=json.dumps(state),
                filter_metadata=json.dumps(screen),
            ),
        )
        return RRSIGate().decide(candidate, parent, ctx)

    assert decide().accepted
    state["winning_components"] = ["skill"]
    assert not decide().accepted
