# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Target classification and Evaluator admission after a rejected native output."""

from types import SimpleNamespace

import pytest

from corsi.adapters.targets.harness.agent import AgentTarget
from corsi.substrate.evaluation.evaluator import Evaluator, Recovery, Task
from corsi.substrate.metering.external_usage import UsageStats
from corsi.substrate.storage.snapshot_store import FileRules, FileState, SnapshotStore, build_snapshot
from tests.support.evaluation import Benchmark


@pytest.mark.parametrize(
    "finish_reason,cap,retries,kind",
    [
        pytest.param(None, 32, 1, "execution", id="unexplained-protocol-error-does-not-retry"),
        pytest.param("max_output_tokens", 16, 1, "output_limit", id="output-limit-at-cap-does-not-retry"),
        pytest.param("max_output_tokens", 32, 0, "output_limit", id="recovery-disabled-does-not-retry"),
    ],
)
def test_target_failure_does_not_dispatch_again(
    tmp_path,
    monkeypatch,
    finish_reason,
    cap,
    retries,
    kind,
):
    store = SnapshotStore(tmp_path, FileRules(lambda _: True, "test"))
    snapshot = store.save(build_snapshot({"prompts/system.md": FileState(b"system")}))
    target = AgentTarget(
        tmp_path,
        "run",
        dict(
            backend="codex",
            max_tokens=16,
            max_retry_tokens=cap,
            failure_policy="score",
            container_image="fixture:image",
            model_only_network=True,
            trusted_model_gateway=True,
            upstream_stream=True,
            max_calls=3,
        ),
    )
    error = "Upstream Responses protocol error"
    trace = [dict(type="model_usage", finish_reason=finish_reason)]
    dispatched = []

    def adapter(llm, timeout):
        def run_task(*args, **kwargs):
            dispatched.append(llm["max_tokens"])
            return (
                "",
                trace,
                UsageStats(
                    prompt_tokens=20,
                    completion_tokens=3,
                    total_tokens=23,
                    llm_calls=1,
                ),
                error,
            )

        return SimpleNamespace(run_task=run_task)

    monkeypatch.setenv("OPENAI_API_KEY", "fixture-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://fixture.invalid/v1")
    monkeypatch.setenv("MODEL_NAME", "fixture")
    monkeypatch.setattr(target, "_adapter", adapter)
    benchmark = Benchmark()
    facts = []
    task = Task("question", "question", "test", {"prompt": "Return only 42."})
    from tests.support.benchmark import evaluation_prepared

    report = Evaluator(
        [task], target, benchmark, facts.append, prepared=evaluation_prepared(benchmark, [task])
    ).evaluate(
        run_id="run",
        evaluation_id="eval",
        snapshot_id=snapshot.snapshot_id,
        split="test",
        recovery=Recovery(max_retries=retries, initial_delay=0, max_delay=0),
    )

    assert dispatched == [16] and benchmark.calls == 0
    (call,) = report["items"][0]["calls"]
    failure = call["failure_facts"]["output"]
    assert failure["failure_kind"] == kind and failure["error"] == error
    assert failure["answer"] == "" and failure["usage"]["total_tokens"] == 23
    assert not any(fact["kind"] == "recovery" for fact in facts)
    assert report["failure_scored"] == 1 and report["metrics"]["score"] == 0
