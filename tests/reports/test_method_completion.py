# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""C YAML adapters reuse existing methods without changing A/B."""

import pytest

from corsi.run.native_methods import completed


@pytest.mark.parametrize(
    "method,reason",
    [
        ("gepa", "epoch_limit"),
        ("gepa", "metric_budget"),
        ("ace", "stream_finished"),
        ("ahe", "max_steps"),
        ("ahe", "target_score"),
        ("opro", "attempt_limit"),
    ],
)
def test_method_completion_requires_matching_method_and_valid_terminal(method, reason):
    report = dict(reason=reason, selected_version="selected", complete_read=True)
    assert completed(report, dict(evolution=dict(strategy=method)))
    assert not completed(
        dict(report, reason="budget_exhausted"), dict(evolution=dict(strategy=method))
    )
    assert not completed(dict(report, complete_read=False), dict(evolution=dict(strategy=method)))
    if reason != "attempt_limit":
        assert not completed(report, dict(evolution=dict(strategy="component_rca")))
    from corsi.reports.publication import _final, _state

    config = dict(evolution=dict(strategy=method))
    report.update(
        evaluations=[
            dict(
                split="test",
                snapshot_id="selected",
                complete=True,
                coverage=1,
                metrics=dict(correct=1),
            )
        ]
    )
    assert _final(report, config)["metrics"]["correct"] == 1
    assert "提前" not in _state(report, None, config)


def test_deadline_allows_only_auditable_selected_result_and_legacy_ace_can_finish():
    from corsi.reports.publication import _final
    from corsi.run.native_methods import audit_eligible

    deadline = dict(reason="deadline", selected_version="selected", complete_read=True)
    assert audit_eligible(deadline)
    assert not completed(deadline)
    assert not audit_eligible(dict(deadline, selected_version=None))
    assert not audit_eligible(dict(deadline, complete_read=False))
    assert not audit_eligible(dict(deadline, reason="budget_exhausted"))
    deadline["evaluations"] = [
        dict(split="test", snapshot_id="selected", complete=True, coverage=1)
    ]
    assert _final(deadline) == deadline["evaluations"][0]
    assert completed(
        dict(deadline, reason="stream_finished"),
        dict(method="ace", evolution=dict(strategy="component_rca")),
    )
