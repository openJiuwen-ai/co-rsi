# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""C YAML adapters reuse existing methods without changing A/B."""

from types import SimpleNamespace


def test_ahe_timeout_skips_mutation_and_preserves_parent():
    from unittest.mock import Mock

    from corsi.kernel.execution.supervisor import ExecutionFailed
    from library.algorithms.ahe import orchestrator as ahe

    timeout = ExecutionFailed(
        dict(
            status="failed",
            failure_kind="SandboxError",
            reason="SandboxError: Sandbox execution deadline reached",
        )
    )
    report = dict(
        evaluation_id="baseline", complete=True, metrics=dict(correct=0.5),
        conditions=dict(tasks=[], metrics=dict(correct=dict(direction="maximize"))),
    )
    diagnosis = object()
    runtime = SimpleNamespace(
        config=dict(primary_metric="correct", run_seed=42),
        run_id="test",
        tasks=[],
        load_record=lambda _: None,
        start=Mock(),
        fail=Mock(),
        record=Mock(),
        evaluate=Mock(return_value=report),
        import_round=Mock(return_value=(0, None)),
        rounds=lambda method, start, *, limit: iter(range(start, limit)),
        commit_round=Mock(),
        stop_reason=Mock(return_value=None),
        version_state=Mock(return_value=dict(current_version="root")),
        promote=Mock(),
        finish_selected=Mock(),
        operators=SimpleNamespace(
            rollout="rollout", diagnose="diagnose", optimize="optimize"
        ),
    )

    def call(operator, **kwargs):
        if operator == "rollout":
            return report
        if operator == "diagnose":
            return diagnosis
        if operator == "optimize":
            assert kwargs["stage_input"]["diagnosis"] is diagnosis
            raise timeout
        raise AssertionError(f"Unexpected operator: {operator}")

    runtime.call = Mock(side_effect=call)
    ahe.AHEOrchestrator().run(
        SimpleNamespace(runtime=runtime, root="root", config=dict(max_steps=1, target_score=1))
    )
    assert [call.args[0] for call in runtime.call.call_args_list] == ["rollout", "diagnose", "optimize"]
    runtime.fail.assert_called_once_with("attempt-0", str(timeout))
    saved = runtime.record.call_args.args[1]
    assert (saved["current_version"], saved["evaluation_id"], saved["previous"]) == ("root", "baseline", None)
    runtime.finish_selected.assert_called_once_with("max_steps", ["root"], "root")
    cleanup = ExecutionFailed(
        dict(
            status="failed",
            failure_kind="SandboxError",
            reason="SandboxError: Sandbox cleanup is not confirmed",
        )
    )
    assert not cleanup.timed_out


def test_ahe_deadline_retains_best_evaluated_version(monkeypatch):
    from unittest.mock import Mock

    from library.algorithms.ahe import orchestrator as ahe

    def report(score):
        return dict(
            evaluation_id=f"score-{score}",
            complete=True,
            metrics=dict(correct=score),
            conditions=dict(metrics=dict(correct=dict(direction="maximize"))),
        )

    runtime = SimpleNamespace(
        config=dict(primary_metric="correct"),
        evaluate=lambda *args: report(0.74),
        import_round=lambda _: (0, None),
        rounds=lambda method, start, *, limit: iter(range(start, limit)),
        commit_round=Mock(),
        stop_reason=Mock(side_effect=[None, None, "deadline"]),
        version_state=lambda: dict(current_version="latest"),
        promote=Mock(),
        finish_selected=Mock(),
    )
    monkeypatch.setattr(
        ahe,
        "_step",
        Mock(side_effect=[("best", report(0.82), None, []), ("latest", report(0.8), None, [])]),
    )
    ahe.AHEOrchestrator().run(
        SimpleNamespace(runtime=runtime, root="root", config=dict(max_steps=5, target_score=1))
    )
    runtime.promote.assert_called_once_with("best", key="ahe:promotion")
    runtime.finish_selected.assert_called_once_with("deadline", ["best"], "best")
