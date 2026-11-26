# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""C YAML adapters reuse existing methods without changing A/B."""

from types import SimpleNamespace


def test_ahe_timeout_skips_mutation_and_preserves_parent(monkeypatch):
    from unittest.mock import Mock

    from corsi.kernel.execution.supervisor import ExecutionFailed
    from library.orchestrators.ahe import orchestrator as ahe

    timeout = ExecutionFailed(
        dict(
            status="failed",
            failure_kind="SandboxError",
            reason="SandboxError: Sandbox execution deadline reached",
        )
    )
    report = dict(evaluation_id="baseline", complete=True, conditions=dict(tasks=[]))
    runtime = SimpleNamespace(
        config=dict(primary_metric="correct", run_seed=42),
        run_id="test",
        tasks=[],
        load_record=lambda _: None,
        start=Mock(),
        fail=Mock(),
        record=Mock(),
        operators=SimpleNamespace(
            select="select", rollout="rollout", diagnose="diagnose", optimize="optimize"
        ),
    )

    def call(operator, **kwargs):
        if operator == "select":
            return SimpleNamespace(parent_id="root")
        if operator == "rollout":
            return report
        if operator == "optimize":
            raise timeout

    runtime.call = call
    result = ahe._step(runtime, {}, 0, "root", report, None, [])
    assert result[:3] == ("root", report, None)
    runtime.fail.assert_called_once_with("attempt-0", str(timeout))
    assert runtime.record.call_args.args[1]["current_version"] == "root"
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

    from library.orchestrators.ahe import orchestrator as ahe

    def report(score):
        return dict(
            complete=True,
            metrics=dict(correct=score),
            conditions=dict(metrics=dict(correct=dict(direction="maximize"))),
        )

    runtime = SimpleNamespace(
        config=dict(primary_metric="correct"),
        evaluate=lambda *args: report(0.74),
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
