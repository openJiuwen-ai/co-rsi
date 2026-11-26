# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Deterministic fixed graders are explained without changing metering facts."""

import json
from copy import deepcopy
from types import SimpleNamespace

import pytest

from corsi.reports import usage as usage

pytestmark = pytest.mark.unit


def binding(name, wrapped):
    value = dict(module="corsi.adapters.benchmarks.fixed_dataset.benchmark", name=name, config={})
    if wrapped:
        value = dict(
            module="corsi.adapters.benchmarks.ace_reflection",
            name="ACEReflectionBenchmark",
            config=dict(benchmark=value),
        )
    return value


def fact(purpose, metering="none"):
    return dict(
        context=dict(purpose=purpose),
        metering=metering,
        usage=dict(complete=False),
        call_count=None,
    )


@pytest.mark.parametrize(
    "name",
    ["FixedSearchQA", "FixedHotpotQA", "FixedNaturalQuestions", "FixedTriviaQA", "FixedMuSiQue"],
)
@pytest.mark.parametrize("wrapped", [False, True])
def test_only_deterministic_grade_gaps_are_explained(name, wrapped):
    grader = binding(name, wrapped)
    facts = [fact("grading_usage"), fact("target_usage", "external")]
    raw = dict(incomplete_usage=2, unknown_call_counts=2, incomplete_cost=2, unmetered=1)
    before = deepcopy((facts, raw))
    explained = usage.explain(raw, facts, grader)
    assert explained == dict(
        deterministic_grading_records=1,
        incomplete_usage=1,
        unknown_call_counts=1,
        incomplete_cost=1,
    )
    assert (facts, raw) == before
    zero_model = usage.explain(
        dict(incomplete_usage=1, unknown_call_counts=1, incomplete_cost=1), [facts[0]], grader
    )
    assert zero_model == dict(
        deterministic_grading_records=1,
        incomplete_usage=0,
        unknown_call_counts=0,
        incomplete_cost=0,
    )
    assert (
        usage.explain(raw, facts, binding("UnknownGrader", wrapped))[
            "deterministic_grading_records"
        ]
        == 0
    )


@pytest.mark.parametrize("wrapped", [False, True])
def test_report_interpretation_uses_fixed_grader_identity_and_preserves_ledger(
    tmp_path, monkeypatch, wrapped
):
    identity = dict(config=dict(evaluation=dict(benchmark=binding("FixedHotpotQA", wrapped))))
    (tmp_path / "identity.json").write_text(json.dumps(identity))
    (tmp_path / "grade.json").write_text(json.dumps(fact("grading_usage")))
    (tmp_path / "target.json").write_text(json.dumps(fact("target_usage", "external")))
    rows = dict(
        runtime_recorded=[
            dict(
                event=dict(
                    metadata=dict(key="recipe:identity"), artifacts=[dict(path="identity.json")]
                )
            )
        ],
        usage_recorded=[
            dict(sequence=2, event=dict(artifacts=[dict(path="grade.json")])),
            dict(sequence=3, event=dict(artifacts=[dict(path="target.json")])),
        ],
    )
    archive = SimpleNamespace(directory=tmp_path, query=lambda **query: rows[query["kind"]])
    monkeypatch.setattr(usage, "SnapshotStore", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(usage, "Archive", lambda *_args, **_kwargs: archive)
    report = dict(
        run_id="fixed-run",
        sequence=3,
        usage=dict(incomplete_usage=2, unknown_call_counts=2, incomplete_cost=2, unmetered=1),
    )
    original = deepcopy(report)
    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    interpretation = usage.interpretation(tmp_path, report)
    assert interpretation == dict(
        deterministic_grading_records=1,
        incomplete_usage=1,
        unknown_call_counts=1,
        incomplete_cost=1,
    )
    assert (
        report == original
        and {path.name: path.read_bytes() for path in tmp_path.iterdir()} == before
    )
