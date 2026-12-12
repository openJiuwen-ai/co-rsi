# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""P0-2 tests for 4-stage lifecycle, dual clocks, retry exclusion, and bounded cancel drain."""

from __future__ import annotations

import gc
import threading
import time
from types import SimpleNamespace

import pytest

from corsi.kernel.scheduling import (
    CancelToken,
    ClockBudget,
    Coordinator,
    ExecutionLifecycle,
    ExecutionRequest,
    ExecutionStage,
    InfeasibleRequestError,
    RetryPolicy,
    RunningSubstate,
    TeardownSubstate,
)


class FakeClock:
    def __init__(self, initial: float = 0.0) -> None:
        self.now = initial

    def __call__(self) -> float:
        return self.now

    def advance(self, delta: float) -> float:
        self.now += delta
        return self.now


def test_four_stage_lifecycle_transitions_and_illegal_jump_rejected() -> None:
    clock = FakeClock(100.0)
    budget = ClockBudget(wall_timeout_sec=300.0, working_timeout_sec=10.0)
    lc = ExecutionLifecycle("exec-1", budget, clock_fn=clock)
    assert lc.stage == ExecutionStage.QUEUED

    with pytest.raises(ValueError, match="Illegal ExecutionStage transition"):
        lc.transition_to(ExecutionStage.COMPLETED)

    lc.transition_to(ExecutionStage.ACQUIRING)
    lc.transition_to(ExecutionStage.RUNNING)
    assert lc.running_substate == RunningSubstate.ACTIVE
    lc.transition_to(ExecutionStage.TEARDOWN)
    assert lc.teardown_substate == TeardownSubstate.DRAINING
    lc.enter_verifying_release()
    assert lc.teardown_substate == TeardownSubstate.VERIFYING_RELEASE
    lc.transition_to(ExecutionStage.COMPLETED)
    assert lc.stage == ExecutionStage.COMPLETED

    # QUEUED -> TIMED_OUT is allowed when wall_deadline expires before dispatch.
    queued_lc = ExecutionLifecycle("exec-qto", budget, clock_fn=clock)
    queued_lc.transition_to(ExecutionStage.TIMED_OUT)
    assert queued_lc.stage == ExecutionStage.TIMED_OUT


def test_dual_clock_pauses_working_limit_during_queue_acquire_and_suspended_waits() -> None:
    clock = FakeClock(0.0)
    budget = ClockBudget(
        wall_timeout_sec=300.0,
        working_timeout_sec=10.0,
        acquire_timeout_sec=120.0,
        teardown_timeout_sec=30.0,
    )
    lc = ExecutionLifecycle("exec-dual", budget, clock_fn=clock)

    # 100s in Queued: wall ticks, working stays 0 -> NO working_limit timeout.
    lc.set_wait_reason("frontier_full")
    clock.advance(100.0)
    assert lc.clock.working_elapsed == 0.0
    assert lc.clock.check_timeout() is None

    # 50s in Acquiring: wall ticks (150s), working stays 0.
    lc.transition_to(ExecutionStage.ACQUIRING)
    clock.advance(50.0)
    assert lc.clock.working_elapsed == 0.0
    assert lc.clock.check_timeout() is None

    # 4s Active in Running, then 80s Suspended (429 backoff / waiting_child).
    lc.transition_to(ExecutionStage.RUNNING)
    clock.advance(4.0)
    assert lc.clock.working_elapsed == pytest.approx(4.0)
    lc.suspend("model_rate_limit")
    clock.advance(80.0)
    assert lc.clock.working_elapsed == pytest.approx(4.0)
    assert lc.clock.wall_elapsed == pytest.approx(234.0)
    assert lc.clock.check_timeout() is None

    # Resume and run 7s more Active -> working_elapsed=11s >= 10s -> working_limit triggers!
    lc.resume()
    clock.advance(7.0)
    assert lc.clock.working_elapsed == pytest.approx(11.0)
    assert lc.clock.check_timeout() == "working_limit"

    # Separate acquire_timeout and teardown_timeout checks.
    acq_budget = ClockBudget(wall_timeout_sec=500.0, acquire_timeout_sec=15.0)
    acq_lc = ExecutionLifecycle("exec-acq", acq_budget, clock_fn=clock)
    acq_lc.transition_to(ExecutionStage.ACQUIRING)
    clock.advance(15.0)
    assert acq_lc.clock.check_timeout() == "acquire_timeout"

    td_lc = ExecutionLifecycle("exec-td", ClockBudget(wall_timeout_sec=500.0, teardown_timeout_sec=5.0), clock_fn=clock)
    td_lc.transition_to(ExecutionStage.ACQUIRING)
    td_lc.transition_to(ExecutionStage.TEARDOWN)
    clock.advance(5.0)
    assert td_lc.clock.check_timeout() == "teardown_timeout"


def test_retry_policy_excludes_deterministic_errors_even_when_retryable_flag_set() -> None:
    policy = RetryPolicy(max_retries=3, initial_delay_sec=0.5, max_delay_sec=10.0)

    class FakeCompiledErr(RuntimeError):
        retryable = True

    class CompilationError(RuntimeError):
        retryable = True

    class ScopeViolation(RuntimeError):
        retryable = True

    assert not policy.classify_exception(CompilationError("bad kernel")).retryable
    assert not policy.classify_exception(ScopeViolation("out of scope")).retryable
    assert not policy.classify_exception(FakeCompiledErr("Official evaluation compilation failed")).retryable
    assert not policy.classify_exception(InfeasibleRequestError("8 GPUs requested")).retryable
    assert not policy.classify_result(
        {"status": "failed", "reason": "working_limit reached", "retryable": True}
    ).retryable

    # Transient HTTP 429 and connection resets ARE retryable up to max_retries.
    decision_429 = policy.classify_result({"status": "failed", "http_status": 429, "reason": "rate limited"}, attempt=0)
    assert decision_429.retryable is True
    assert decision_429.is_rate_limit is True
    assert decision_429.backoff_sec >= 0.5

    decision_net = policy.classify_exception(ConnectionResetError("peer reset"), attempt=1)
    assert decision_net.retryable is True
    assert decision_net.backoff_sec == pytest.approx(1.0)


def test_cancel_token_wakes_sleep_immediately_and_coordinator_stops_queued_dispatch() -> None:
    token = CancelToken()
    child = CancelToken(parent=token)

    def _trigger() -> None:
        time.sleep(0.02)
        token.cancel("user_abort")

    t = threading.Thread(target=_trigger, daemon=True)
    t.start()
    started = time.monotonic()
    completed = child.sleep(5.0)
    elapsed = time.monotonic() - started
    t.join(timeout=1.0)
    assert completed is False
    assert child.is_cancelled is True
    assert child.reason == "user_abort"
    assert elapsed < 0.5

    # Bounded drain stops on deadline without hanging.
    clock = FakeClock(0.0)
    calls = []

    def cb1(rem: float) -> None:
        calls.append(("cb1", rem))
        clock.advance(0.6)

    def cb2(rem: float) -> None:
        calls.append(("cb2", rem))

    ok, errs = token.bounded_drain([cb1, cb2], timeout_sec=0.5, clock=clock)
    assert ok is False
    assert errs == []
    assert [c[0] for c in calls] == ["cb1"]

    # Coordinator cancel_all prevents queued execution from dispatching.
    dispatched: list[str] = []

    def iterate(execution_id, **options):
        dispatched.append(execution_id)
        yield

    def steps(key):
        yield ExecutionRequest((key,), {})

    kernel = SimpleNamespace(stop_reason=lambda: None, executor=SimpleNamespace(iterate=iterate))
    coord = Coordinator(kernel, scheduling={"quotas": {"search": {"frontier": 2}, "compute": {"slots": 1}}})
    h1 = coord.submit("first", lambda: steps("first"))
    h2 = coord.submit("second", lambda: steps("second"))
    coord.tick()
    coord.tick()
    assert dispatched == ["first"]
    coord.cancel_all("stop_now")
    coord.tick()
    assert dispatched == ["first"]
    assert h2.done()
    assert h1.done()


def test_cancel_token_children_use_weakref_without_leaking() -> None:
    parent = CancelToken()
    ephemeral = [CancelToken(parent=parent) for _ in range(50)]
    assert len(parent._children) == 50
    del ephemeral
    gc.collect()
    assert len(parent._children) == 0
