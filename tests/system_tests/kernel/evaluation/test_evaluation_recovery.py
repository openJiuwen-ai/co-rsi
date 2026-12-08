# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

import pytest

from corsi.contracts.benchmark import AdapterError
from corsi.kernel.evaluation.managed import ManagedEvaluation
from tests.support.benchmark import evaluation_prepared
from tests.support.evaluation import Benchmark, Target


@pytest.mark.parametrize("retryable,fatal", [(True, False), (False, True), (False, False)])
def test_managed_error_transport_preserves_recovery_facts(tmp_path, retryable, fatal):
    from corsi.contracts.benchmark import Task
    from corsi.kernel.execution.supervisor import ProcessExecutor

    runner = ManagedEvaluation(
        ProcessExecutor(tmp_path / "executions"),
        dict(
            module=__name__,
            name="FailingTarget",
            config=dict(retryable=retryable, fatal=fatal),
        ),
        dict(
            module="tests.support.evaluation",
            name="Benchmark",
            prepared=evaluation_prepared(Benchmark, ()),
            runtime=dict(directory=str(tmp_path), run_id="run", root_id="snapshot"),
        ),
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


class FailingTarget(Target):
    """Importable error source for the real managed-call transport contract."""

    def __init__(self, *, retryable=False, fatal=False):
        super().__init__()
        self.retryable, self.fatal = retryable, fatal

    def execute(self, snapshot_id, task, *, timeout):
        raise AdapterError(
            "controlled failure",
            retryable=self.retryable,
            fatal=self.fatal,
            facts={"cause": "test", "attempted": True},
        )
