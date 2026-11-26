# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Fixed logical deadlines and retry authorization through Kernel dispatch."""

import time

import pytest

from corsi.kernel.execution.supervisor import ExecutionFailed, ExecutionUncertain
from corsi.kernel.recipe import RecipeError
from tests.support.kernel_runtime import make_kernel
from tests.support.recipe import resolve


def intercept_dispatch(kernel, execute):
    def iterate(*args, **kwargs):
        yield from ()
        return execute(*args, **kwargs)

    kernel.executor.iterate = iterate


@pytest.mark.parametrize(
    "value,path",
    [
        (None, "stage_overrides"),
        ({"unknown": {"timeout": 1}}, "unknown"),
        ({"optimize": {}}, "optimize.timeout"),
        ({"optimize": {"timeout": True}}, "optimize.timeout"),
        ({"optimize": {"timeout": 0}}, "optimize.timeout"),
        ({"optimize": {"timeout": float("inf")}}, "optimize.timeout"),
        ({"optimize": {"timeout": 1, "retry": 2}}, "optimize.retry"),
    ],
)
def test_recipe_rejects_invalid_overrides(recipe_config, tmp_path, value, path):
    recipe_config["loop"]["stage_overrides"] = value
    with pytest.raises(RecipeError, match=path):
        resolve(recipe_config, tmp_path)
    assert not (tmp_path / "prepare.log").exists()


def test_equivalent_override_identity(recipe_config, tmp_path):
    original = resolve(recipe_config, tmp_path).config
    recipe_config["loop"]["stage_overrides"] = {
        "optimize": {"timeout": original["loop"]["stage_timeout"]}
    }
    assert resolve(recipe_config, tmp_path).config == original
    recipe_config["loop"]["stage_overrides"]["optimize"]["timeout"] = 123
    assert resolve(recipe_config, tmp_path).config["loop"]["stage_overrides"] == {
        "optimize": {"timeout": 123}
    }


@pytest.mark.parametrize("safe,count", [(True, 3), (False, 1)])
def test_retry_preserves_deadline_and_requires_safe(tmp_path, safe, count):
    kernel, _ = make_kernel(tmp_path, stage_overrides={"select": {"timeout": 15}})
    kernel.operators["select"]["retry_safe"] = safe
    calls = []

    def execute(*args, **kwargs):
        timing = kernel.journal.get("attempt:select:deadline")
        assert timing["effective_timeout"] == 15
        assert kwargs["timeout"] == 15
        assert kwargs["deadline"] == timing["deadline"]
        calls.append(kwargs["deadline"])
        return dict(status="failed", retryable=True, reason="temporary")

    intercept_dispatch(kernel, execute)
    with pytest.raises(ExecutionFailed):
        kernel._stage("attempt", "select", [], lambda value: value)
    assert len(calls) == count and len(set(calls)) == 1


def test_expired_stage_does_not_dispatch_or_refresh(tmp_path):
    kernel, _ = make_kernel(tmp_path)
    deadline = time.time() - 1
    kernel.journal.put("attempt:select:deadline", dict(deadline=deadline))
    kernel.executor.iterate = lambda *a, **kw: pytest.fail("Expired execution dispatched")
    with pytest.raises(ExecutionFailed):
        kernel._stage("attempt", "select", [], lambda value: value)
    assert kernel.journal.get("attempt:select:deadline")["deadline"] == deadline
    assert kernel.journal.get("attempt:select:start:0") is None


def test_old_start_without_timestamp_fails_closed(tmp_path):
    kernel, _ = make_kernel(tmp_path)
    kernel.journal.put(
        "attempt:select:start:0", dict(execution_id="run:attempt:select:0", workspace=None)
    )
    kernel.executor.recover = lambda identity: None
    with pytest.raises(ExecutionUncertain):
        kernel._stage("attempt", "select", [], lambda value: value)
    assert kernel.journal.get("attempt:select:deadline") is None


def test_timeout_never_retries(tmp_path):
    kernel, _ = make_kernel(tmp_path)
    calls = []

    def execute(*args, **kwargs):
        calls.append(args)
        return dict(status="timeout", retryable=True, reason="timeout")

    intercept_dispatch(kernel, execute)
    with pytest.raises(ExecutionFailed):
        kernel._stage("attempt", "select", [], lambda value: value)
    assert len(calls) == 1


@pytest.mark.parametrize("stage", ["select", "rollout", "diagnose", "optimize", "filter", "gate"])
def test_all_stages_persist_timing_before_dispatch(tmp_path, stage):
    from types import SimpleNamespace

    kernel, root = make_kernel(tmp_path, stage_timeout=30, stage_overrides={stage: {"timeout": 20}})
    kernel.deadline = time.time() + 10

    def execute(*args, **kwargs):
        timing = kernel.journal.get(f"attempt:{stage}:deadline")
        assert timing["effective_timeout"] == 20
        assert timing["deadline"] == kernel.deadline == kwargs["deadline"]
        return dict(status="timeout", reason="timeout", retryable=False)

    intercept_dispatch(kernel, execute)
    args = (
        [SimpleNamespace(snapshot_id="parent"), SimpleNamespace(snapshot_id="candidate")]
        if stage == "filter"
        else []
    )
    # Filter wire arguments use the real serializable view contract.
    if stage == "filter":
        from corsi.contracts.models import ScopeView

        args = [ScopeView("parent", {}), ScopeView("candidate", {})]
    with pytest.raises(ExecutionFailed):
        kernel._stage("attempt", stage, args, lambda value: value, parent=root)


def test_timing_write_failure_prevents_execution(tmp_path):
    kernel, _ = make_kernel(tmp_path)

    def failed(*args):
        raise OSError("disk unavailable")

    kernel.journal.put = failed
    kernel.executor.iterate = lambda *a, **kw: pytest.fail("Dispatched without timing")
    with pytest.raises(OSError, match="disk unavailable"):
        kernel._stage("attempt", "select", [], lambda value: value)


def test_completed_legacy_result_can_commit_without_start_timestamp(tmp_path):
    kernel, _ = make_kernel(tmp_path)
    kernel.journal.put(
        "attempt:select:start:0", dict(execution_id="run:attempt:select:0", workspace=None)
    )
    kernel.executor.recover = lambda identity: dict(status="completed", value="saved")
    kernel.executor.iterate = lambda *a, **kw: pytest.fail("Completed result dispatched again")
    recorded = []
    kernel._record_stage = lambda *args, **kwargs: recorded.append(args)
    assert kernel._stage("attempt", "select", [], lambda value: value) == "saved"
    assert kernel.journal.get("attempt:select")["value"] == "saved"
    assert recorded == [("attempt", "select", "saved")]
    assert kernel.journal.get("attempt:select:deadline") is None
