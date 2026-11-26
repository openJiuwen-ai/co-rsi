# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Confirmed supervisor termination is distinct from an uncertain owner."""

from types import SimpleNamespace

import pytest

from corsi.kernel.evaluation.managed import ManagedEvaluation
from corsi.substrate.evaluation.evaluator import AdapterError


@pytest.mark.parametrize(
    "policy,reason,retryable",
    [(True, "timeout", True), (False, "timeout", False), (True, "cancelled", False)],
)
def test_confirmed_timeout_policy(policy, reason, retryable):
    runner = ManagedEvaluation.__new__(ManagedEvaluation)
    runner.target = SimpleNamespace(allow_failure_scores=policy)
    with pytest.raises(AdapterError) as raised:
        runner._value(
            dict(status="failed", reason=reason, execution=dict(termination_reason=reason))
        )
    assert raised.value.retryable is retryable


@pytest.mark.parametrize("retryable,fatal", [(True, False), (False, True), (False, False)])
def test_managed_error_transport_preserves_recovery_facts(tmp_path, retryable, fatal):
    from corsi.kernel.execution.supervisor import ProcessExecutor
    from corsi.substrate.evaluation.evaluator import Task

    runner = ManagedEvaluation(
        ProcessExecutor(tmp_path / "executions"),
        dict(
            module="tests.support.evaluation",
            name="FailingTarget",
            config=dict(retryable=retryable, fatal=fatal),
        ),
        dict(module="tests.support.evaluation", name="Benchmark"),
    )
    with pytest.raises(AdapterError, match="controlled failure") as raised:
        runner.run("execute", Task("task", "content", "test", {}), None, "snapshot", 10, "failure")
    error = raised.value
    assert (error.retryable, error.fatal) == (retryable, fatal)
    assert error.facts == {"cause": "test", "attempted": True}
    with pytest.raises(AdapterError, match="controlled failure") as recovered:
        runner.recover("failure")
    assert (recovered.value.retryable, recovered.value.fatal) == (retryable, fatal)
    assert recovered.value.facts == error.facts
