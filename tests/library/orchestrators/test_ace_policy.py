# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Selection policy uses real ACE orchestration and scripted learning results."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from library.orchestrators.ace import orchestrator
from library.orchestrators.ace.config import normalize_ace

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "mode,scores,selected",
    [
        ("offline", [1, 0.2, 0.3], "root"),
        ("offline", [0, 1, 0.3], "v1"),
        ("offline", [0, 0.2, 1], "v2"),
        ("offline", [0, 1, 1], "v1"),
        ("online", [], "v2"),
    ],
)
def test_mode_selection_and_stream_mean(monkeypatch, mode, scores, selected):
    rt = Mock(
        spec=[
            "tasks",
            "config",
            "evaluate",
            "stop_reason",
            "load_record",
            "promote",
            "finish_selected",
        ]
    )
    rt.tasks = [
        SimpleNamespace(split="train"),
        SimpleNamespace(split="train"),
        SimpleNamespace(split="val"),
    ]
    rt.config = {"primary_metric": "score"}
    rt.stop_reason.return_value = None
    rt.evaluate.side_effect = [{"complete": True, "metrics": {"score": s}} for s in scores]
    rt.load_record.side_effect = [{"scores": [0.2, 0.4]}, {"scores": [0.9]}]
    step = Mock(side_effect=[("v1", [0.2, 0.4]), ("v2", [0.9])])
    monkeypatch.setattr(orchestrator, "_step", step)
    config = normalize_ace({"mode": mode, "eval_steps": 1, "batch_size": 1, "num_epochs": 1})
    orchestrator.ACEOrchestrator().run(SimpleNamespace(runtime=rt, root="root", config=config))
    assert step.call_args_list[1].args[-1] == "v1"
    rt.promote.assert_called_once_with(selected, key="ace:promotion")
    assert rt.finish_selected.call_args.args == ("stream_finished", [selected], selected)
    if mode == "online":
        rt.evaluate.assert_not_called()
        assert rt.finish_selected.call_args.kwargs["online_score"] == pytest.approx(0.5)
        assert rt.finish_selected.call_args.kwargs["online_tasks"] == 3
    else:
        assert rt.evaluate.call_count == 3


@pytest.mark.parametrize("final_score,selected", [(0.8, "v2"), (0.2, "root")])
def test_offline_final_validation_after_unvalidated_update(monkeypatch, final_score, selected):
    rt = Mock(
        spec=[
            "tasks",
            "config",
            "evaluate",
            "stop_reason",
            "load_record",
            "promote",
            "finish_selected",
        ]
    )
    rt.tasks = [
        SimpleNamespace(split="train"),
        SimpleNamespace(split="train"),
        SimpleNamespace(split="val"),
    ]
    rt.config = {"primary_metric": "score"}
    rt.stop_reason.return_value = None
    rt.evaluate.side_effect = [
        {"complete": True, "metrics": {"score": s}} for s in (0.5, final_score)
    ]
    rt.load_record.return_value = None
    monkeypatch.setattr(orchestrator, "_step", Mock(side_effect=[("v1", []), ("v2", [])]))
    config = normalize_ace({"mode": "offline", "eval_steps": 3, "batch_size": 1, "num_epochs": 1})
    orchestrator.ACEOrchestrator().run(SimpleNamespace(runtime=rt, root="root", config=config))
    assert [c.args for c in rt.evaluate.call_args_list] == [
        ("baseline", "root", "val"),
        ("ace:final-validation", "v2", "val"),
    ]
    rt.promote.assert_called_once_with(selected, key="ace:promotion")
