# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""AHE stopping and last-retained selection, without protocol or storage emulation."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from library.orchestrators.ahe import orchestrator

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "baseline,stop,reason,steps",
    [
        (1, None, "target_score", 0),
        (0, "budget_exhausted", "budget_exhausted", 0),
        (0, None, "max_steps", 2),
    ],
)
def test_ahe_stops_and_returns_last_retained(monkeypatch, baseline, stop, reason, steps):
    rt = Mock(
        spec=["evaluate", "config", "stop_reason", "version_state", "promote", "finish_selected"]
    )
    rt.config = {"primary_metric": "score"}
    rt.evaluate.return_value = {
        "complete": True,
        "metrics": {"score": baseline},
        "conditions": {"metrics": {"score": {"direction": "maximize"}}},
    }
    rt.stop_reason.return_value = stop
    rt.version_state.return_value = {"current_version": "last" if steps else "root"}
    step = Mock(
        side_effect=[
            ("middle", {"metrics": {"score": 0.5}}, {"effect": "helpful"}, []),
            ("last", {"metrics": {"score": 0.2}}, {"effect": "harmful"}, []),
        ]
    )
    monkeypatch.setattr(orchestrator, "_step", step)
    orchestrator.AHEOrchestrator().run(
        SimpleNamespace(runtime=rt, root="root", config={"max_steps": 2, "target_score": 1})
    )
    assert step.call_count == steps
    if steps:
        assert step.call_args_list[1].args[3] == "middle"
        assert step.call_args_list[1].args[5] == {"effect": "helpful"}
    selected = "last" if steps else "root"
    rt.promote.assert_called_once_with(selected, key="ahe:promotion")
    assert rt.finish_selected.call_args.args == (reason, [selected], selected)


def test_ahe_incomplete_baseline_never_runs_step(monkeypatch):
    rt = Mock()
    rt.evaluate.return_value = {"complete": False}
    step = Mock()
    monkeypatch.setattr(orchestrator, "_step", step)
    with pytest.raises(ValueError, match="complete full Train"):
        orchestrator.AHEOrchestrator().run(SimpleNamespace(runtime=rt, root="root", config={}))
    step.assert_not_called()
    rt.promote.assert_not_called()
