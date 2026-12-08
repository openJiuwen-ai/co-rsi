# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""An explicit None round limit retains unbounded GEPA iteration semantics."""

from types import SimpleNamespace

from corsi.kernel.hotfix import RoundConfiguration
from corsi.orchestration.runtime import OrchestrationRuntime


def test_explicit_none_round_limit_is_not_the_run_limit(tmp_path, monkeypatch):
    facts = {}
    kernel = SimpleNamespace(
        config=dict(max_attempts=1),
        operators={},
        model=None,
        archive=SimpleNamespace(directory=tmp_path, query=lambda **kwargs: []),
        journal=SimpleNamespace(get=facts.get, put=lambda key, value: facts.setdefault(key, value)),
    )
    control = RoundConfiguration(kernel)
    kernel.round_configuration = control
    monkeypatch.setattr(control, "_restore", lambda requests, index: None)
    runtime = OrchestrationRuntime(kernel)
    rounds = runtime.rounds("population", limit=None)
    assert [next(rounds) for _ in range(3)] == [0, 1, 2]
    rounds.close()
    assert list(runtime.rounds("bounded-population", limit=1)) == [0]
    assert list(runtime.rounds("default")) == [0]
