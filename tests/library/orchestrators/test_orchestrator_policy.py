# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Real orchestration decisions with scripted call results, without execution."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from corsi.contracts.models import OperatorContext, VersionSummary
from library.orchestrators.default import DefaultOrchestrator
from library.orchestrators.gepa.config import normalize_population
from library.orchestrators.gepa.orchestrator import PopulationOrchestrator

pytestmark = pytest.mark.unit


def runtime(*, candidate="child", guard=True, gate=True):
    """Only script boundary results; production code owns every decision."""
    ops = SimpleNamespace(
        **{name: name for name in ("select", "rollout", "diagnose", "optimize", "filter", "gate")}
    )
    results = dict(
        select=SimpleNamespace(parent_id="root"),
        rollout={"evidence": "train"},
        diagnose=object(),
        optimize={"snapshot_id": candidate},
        filter=SimpleNamespace(accepted=guard, reason="guard"),
        gate=SimpleNamespace(accepted=gate, reason="gate"),
    )
    rt = Mock(
        spec=[
            "operators",
            "call",
            "context",
            "versions",
            "rollout_input",
            "record_candidate",
            "finish_attempt",
            "gate_reports",
            "conclude_gate",
            "evaluate",
            "finish",
            "stop_reason",
            "max_attempts",
            "terminal",
            "started",
            "start",
            "record_experience",
            "fail",
            "tasks",
            "config",
            "register_parent",
            "metric_calls",
            "validation_report",
            "promote",
            "record",
            "load_record",
            "finish_selected",
            "snapshot",
        ]
    )
    rt.operators = ops
    rt.call.side_effect = lambda op, **kwargs: results[op]
    rt.context.return_value = OperatorContext(call_id="attempt-0")
    rt.versions.side_effect = lambda ids: tuple(VersionSummary(v, val_score=0.5) for v in ids)
    rt.gate_reports.return_value = ({"child": True}, {"parent": True})
    rt.evaluate.return_value = {"complete": True}
    rt.stop_reason.return_value = None
    rt.max_attempts = 1
    rt.started.return_value = False
    return rt


@pytest.mark.parametrize(
    "candidate,guard,gate,expected",
    [
        (None, True, True, ["select", "rollout", "diagnose", "optimize"]),
        ("child", False, True, ["select", "rollout", "diagnose", "optimize", "filter"]),
        ("child", True, False, ["select", "rollout", "diagnose", "optimize", "filter", "gate"]),
        ("child", True, True, ["select", "rollout", "diagnose", "optimize", "filter", "gate"]),
    ],
)
def test_default_attempt_stops_at_decision(candidate, guard, gate, expected):
    rt = runtime(candidate=candidate, guard=guard, gate=gate)
    history = (object(),)
    DefaultOrchestrator().attempt(rt, "attempt-0", ["root"], history)
    assert [c.args[0] for c in rt.call.call_args_list] == expected
    assert [c.kwargs["key"] for c in rt.call.call_args_list] == [f"attempt-0:{s}" for s in expected]
    assert rt.call.call_args_list[0].kwargs["input"]["history"] == history
    assert rt.call.call_args_list[3].kwargs["input"]["history"] == history
    if candidate is None or not guard:
        rt.gate_reports.assert_not_called()
        rt.conclude_gate.assert_not_called()
        assert rt.finish_attempt.call_args.args[1] == (
            "no_change" if candidate is None else "rejected_filter"
        )
    else:
        assert rt.conclude_gate.call_args.kwargs["accept"] is gate
        assert rt.conclude_gate.call_args.args[-1] == tuple(reversed(rt.gate_reports.return_value))


@pytest.mark.parametrize(
    "complete,stop,reason",
    [
        (False, None, "baseline_failed"),
        (False, "budget_exhausted", "budget_exhausted"),
        (True, "budget_exhausted", "budget_exhausted"),
    ],
)
def test_default_baseline_and_budget(complete, stop, reason):
    rt = runtime()
    rt.evaluate.return_value = {"complete": complete}
    rt.stop_reason.return_value = stop
    rt.terminal.return_value = None
    DefaultOrchestrator().run(SimpleNamespace(runtime=rt, root="root"))
    rt.call.assert_not_called()
    rt.finish.assert_called_once_with(reason, ["root"] if complete else [])


def test_default_terminal_attempt_passes_history_to_next_attempt():
    rt = runtime(candidate=None)
    rt.max_attempts = 2
    event = dict(
        status="promoted", parent={"snapshot_id": "root"}, candidate={"snapshot_id": "prior"}
    )
    rt.terminal.side_effect = [event, None, dict(status="no_change")]
    DefaultOrchestrator().run(SimpleNamespace(runtime=rt, root="root"))
    rt.start.assert_called_once_with("attempt-1")
    first = rt.call.call_args_list[0].kwargs["input"]
    assert first["attempt"] == "attempt-1"
    assert [v.snapshot_id for v in first["versions"]] == ["root", "prior"]
    assert first["history"][0].candidate_id == "prior"
    rt.finish.assert_called_once_with("attempt_limit", ["root", "prior"])


@pytest.mark.parametrize(
    "direction,scores,selected",
    [
        ("maximize", [0.5, 0.8], "child"),
        ("minimize", [0.5, 0.8], "root"),
        ("maximize", [0.5, 0.5], "root"),
    ],
)
def test_population_terminal_selection(direction, scores, selected):
    rt = runtime()
    rt.tasks = [SimpleNamespace(split="train"), SimpleNamespace(split="val")]
    rt.config = {"evaluation_options": {}, "primary_metric": "score"}
    rt.metric_calls.return_value = 4
    rt.terminal.return_value = dict(status="admitted", candidate={"snapshot_id": "child"})
    rt.validation_report.return_value = {
        "conditions": {"metrics": {"score": {"direction": direction}}}
    }
    rt.versions.side_effect = lambda ids: tuple(
        VersionSummary(v, val_score=scores[i]) for i, v in enumerate(ids)
    )
    rt.load_record.return_value = {"population": [], "metric_calls": 4}
    config = normalize_population({"num_epochs": 1, "reflection_minibatch_size": 1})
    # One full epoch has two batches under the published budget formula.
    rt.stop_reason.side_effect = ["budget_exhausted"]
    rt.terminal.side_effect = [rt.terminal.return_value, None]
    PopulationOrchestrator().run(SimpleNamespace(runtime=rt, root="root", config=config))
    rt.promote.assert_called_once_with(selected, key="population:promotion")
    assert rt.finish_selected.call_args.args == ("budget_exhausted", [selected], selected)
    rt.call.assert_not_called()


@pytest.mark.parametrize(
    "calls,attempts,reason",
    [([4, 4], 0, "metric_budget"), ([3, 5, 5], 1, "metric_budget"), ([0, 1, 2], 2, "epoch_limit")],
)
def test_population_budget_admission(calls, attempts, reason):
    rt = runtime()
    rt.tasks = [SimpleNamespace(split="train"), SimpleNamespace(split="val")]
    rt.config = {"evaluation_options": {}, "primary_metric": "score"}
    rt.metric_calls.side_effect = calls
    rt.terminal.return_value = None
    rt.validation_report.return_value = {
        "conditions": {"metrics": {"score": {"direction": "maximize"}}}
    }
    rt.load_record.return_value = {"population": [], "metric_calls": calls[-1]}
    config = normalize_population(
        {"max_metric_calls": 4, "num_epochs": 1, "reflection_minibatch_size": 1}
    )
    policy = PopulationOrchestrator()
    policy.attempt = Mock()
    rt.terminal.side_effect = [None, dict(status="no_change"), None, dict(status="no_change")]
    policy.run(SimpleNamespace(runtime=rt, root="root", config=config))
    assert policy.attempt.call_count == attempts
    assert rt.finish_selected.call_args.args[0] == reason


@pytest.mark.parametrize(
    "perfect,guard,gate",
    [
        (True, True, True),
        (False, False, True),
        (False, True, False),
        (False, True, True),
    ],
)
def test_population_attempt_decisions(perfect, guard, gate):
    rt = runtime(guard=guard, gate=gate)
    rt.tasks = [SimpleNamespace(split="train", task_id="t", public_input={})]
    rt.config = {
        "primary_metric": "score",
        "operators": {"optimize": {"config": {"optimization_object": {"paths": ["prompt"]}}}},
    }
    report = {
        "items": [{"task_id": "t", "status": "graded", "scores": {"score": 1 if perfect else 0}}],
        "conditions": {"tasks": [("t", "id")]},
    }
    responses = {
        "select": SimpleNamespace(parent_id="root"),
        "rollout": report,
        "diagnose": object(),
        "optimize": {"snapshot_id": "child"},
        "filter": SimpleNamespace(accepted=guard, reason="guard"),
        "gate": SimpleNamespace(accepted=gate, reason="gate"),
    }
    rt.call.side_effect = lambda op, **kwargs: responses[op]
    config = normalize_population({})
    PopulationOrchestrator().attempt(rt, "attempt-0", ["root"], (), 0, config)
    calls = [c.args[0] for c in rt.call.call_args_list]
    if perfect:
        assert calls == ["select", "rollout"]
        assert rt.finish_attempt.call_args.args[2] == "perfect_minibatch"
    elif not guard:
        assert calls[-1] == "filter"
        rt.evaluate.assert_not_called()
    else:
        assert calls == ["select", "rollout", "diagnose", "optimize", "filter", "gate"]
        assert rt.conclude_gate.call_args.kwargs == {"accept": gate, "admission": True}
    rt.evaluate.assert_not_called()
    if perfect or not guard:
        rt.conclude_gate.assert_not_called()


def test_population_passes_reference_versions_to_filter_and_honors_duplicate_result():
    rt = runtime(guard=False)
    rt.tasks = [SimpleNamespace(split="train", task_id="t", public_input={})]
    rt.config = {"primary_metric": "score"}

    def call(operator, **kwargs):
        values = {
            "select": SimpleNamespace(parent_id="root"),
            "rollout": {"items": []},
            "diagnose": object(),
            "optimize": {"snapshot_id": "child"},
            "filter": SimpleNamespace(accepted=False, reason="duplicate_instruction"),
        }
        return values[operator]

    rt.call.side_effect = call
    PopulationOrchestrator().attempt(
        rt,
        "attempt-0",
        ["root", "specialist"],
        (),
        0,
        normalize_population({"skip_perfect_score": False}),
    )
    assert [c.args[0] for c in rt.call.call_args_list] == [
        "select",
        "rollout",
        "diagnose",
        "optimize",
        "filter",
    ]
    assert rt.call.call_args.kwargs["input"]["comparison_versions"] == ("root", "specialist")
    assert rt.finish_attempt.call_args.args[1:] == ("rejected_filter", "duplicate_instruction")
    rt.gate_reports.assert_not_called()
    rt.evaluate.assert_not_called()


def test_default_budget_exception_finishes_without_later_calls():
    from corsi.substrate.metering.llm_meter import BudgetExhausted

    rt = runtime()
    rt.terminal.return_value = None
    rt.call.side_effect = BudgetExhausted("budget_exhausted")
    DefaultOrchestrator().run(SimpleNamespace(runtime=rt, root="root"))
    assert rt.call.call_count == 1
    rt.finish.assert_called_once_with("budget_exhausted", ["root"])
    rt.gate_reports.assert_not_called()
    rt.fail.assert_not_called()
