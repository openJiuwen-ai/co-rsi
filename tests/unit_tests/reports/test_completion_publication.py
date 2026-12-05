# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""C YAML adapters reuse existing methods without changing A/B."""

import pytest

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
def test_method_publication_uses_selected_test_report(method, reason):
    report = dict(reason=reason, selected_version="selected", complete_read=True)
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


def test_deadline_publishes_completed_selected_test_report():
    from corsi.reports.publication import _final

    deadline = dict(reason="deadline", selected_version="selected", complete_read=True)
    deadline["evaluations"] = [
        dict(split="test", snapshot_id="selected", complete=True, coverage=1)
    ]
    assert _final(deadline) == deadline["evaluations"][0]
