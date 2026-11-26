# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""C transport extends the Broker; the original ownership checks stay real."""

import json
from copy import deepcopy


def test_model_usage_explanation_is_conservative_and_keeps_raw_facts():
    from corsi.reports.usage import explain

    grading = dict(
        metering="none",
        context=dict(purpose="grading_usage"),
        usage=dict(complete=False),
        call_count=None,
    )
    facts = [grading, dict(grading, context=dict(purpose="target_usage"))]
    usage = dict(incomplete_usage=2, unknown_call_counts=2, incomplete_cost=2)
    original = deepcopy((usage, facts))
    value = explain(
        usage,
        facts,
        dict(module="corsi.adapters.benchmarks.reference_answer", name="ReferenceAnswerBenchmark"),
    )
    assert value == dict(
        deterministic_grading_records=1,
        incomplete_usage=1,
        unknown_call_counts=1,
        incomplete_cost=1,
    )
    assert (usage, facts) == original
    assert (
        explain(usage, facts, dict(module="untrusted", name="LLMGrader"))["incomplete_usage"] == 2
    )


def test_new_grading_record_cannot_hide_model_usage_missing_in_older_report(tmp_path):
    from types import SimpleNamespace

    from corsi.reports.usage import committed_facts, explain

    model = dict(
        metering="external",
        context=dict(purpose="target_usage"),
        usage=dict(complete=False),
        call_count=None,
    )
    grading = dict(
        metering="none",
        context=dict(purpose="grading_usage"),
        usage=dict(complete=False),
        call_count=None,
    )
    rows = []
    for sequence, fact in [(10, model), (11, grading)]:
        path = f"{sequence}.json"
        (tmp_path / path).write_text(json.dumps(fact))
        rows.append(dict(sequence=sequence, event=dict(artifacts=[dict(path=path)])))
    archive = SimpleNamespace(directory=tmp_path, query=lambda **kwargs: rows)
    frozen = committed_facts(archive, 10)
    assert frozen == [model]
    value = explain(
        dict(incomplete_usage=1, unknown_call_counts=1, incomplete_cost=1),
        frozen,
        dict(module="corsi.adapters.benchmarks.reference_answer", name="ReferenceAnswerBenchmark"),
    )
    assert value["incomplete_usage"] == value["unknown_call_counts"] == 1
    assert value["deterministic_grading_records"] == 0
