# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Real ProcessExecutor subprocess dispatch helpers for orthogonal primitives."""

from __future__ import annotations

import hashlib
import math
import tempfile
import time
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from corsi.contracts.interfaces import StatePermissionError
from corsi.contracts.models import EditReceipt, OperatorContext, Snapshot
from corsi.kernel.dispatch.worker import ExecutionFailed, ExecutionUncertain, ProcessExecutor, decode, encode
from corsi.kernel.dispatch.worker_model import collect_usage
from corsi.kernel.scheduling import ExecutionRequest
from corsi.kernel.state.state_service import StateService
from corsi.orchestration.capabilities import (
    _build_subprocess_model_config,
    _build_subprocess_trainer_config,
    can_retry_external_worker,
)
from corsi.substrate.metering.llm_meter import BudgetExhausted
from corsi.substrate.storage.scope_guard import ScopeGuard
from corsi.substrate.storage.snapshot_store import CandidateDirectory


def _get_executor(kernel: Any) -> ProcessExecutor:
    existing = getattr(kernel, "executor", None)
    if existing is not None:
        return existing
    archive = getattr(kernel, "archive", None)
    if archive is None:
        raise RuntimeError("Subprocess execution requires either kernel.executor or kernel.archive")
    return ProcessExecutor(Path(archive.directory) / "executions", events=getattr(kernel, "events", None))


def _wire_context(ctx: OperatorContext) -> OperatorContext:
    return replace(
        ctx,
        state=None,
        llm=None,
        agent=None,
        trainer=None,
        model_catalog=None,
        record=None,
    )


def _checkpoint(kernel: Any, label: str) -> None:
    cb = getattr(kernel, "checkpoint", None)
    if callable(cb):
        cb(label)


def _load_execution(kernel: Any, key: str, ordinal: int) -> Mapping[str, Any] | None:
    journal = getattr(kernel, "journal", None)
    if journal is None or not callable(getattr(journal, "get", None)):
        return None
    saved = journal.get(f"{key}:execution:{ordinal}")
    return saved if isinstance(saved, Mapping) else None


def _wall_time() -> float:
    from corsi.kernel import runtime as kernel_runtime

    return float(kernel_runtime.time.time())


def _is_coordinator_teardown_cancel(kernel: Any, result: Mapping[str, Any]) -> bool:
    if not result.get("cancelled"):
        return False
    coordinator = getattr(kernel, "coordinator", None)
    cancel_token = getattr(coordinator, "cancel_token", None)
    return getattr(cancel_token, "reason", None) == "coordinator_closed"


def _spec_retry_safe(spec: Mapping[str, Any]) -> bool:
    if "retry_safe" in spec:
        return bool(spec["retry_safe"])
    try:
        from corsi.kernel.runtime import operator_class

        op_cls = operator_class(dict(spec))
    except (ImportError, KeyError, ValueError, TypeError, AttributeError):
        return False
    configured = getattr(op_cls, "configured_retry_safe", None)
    if callable(configured):
        return bool(configured(spec.get("config") or {}))
    return bool(getattr(op_cls, "retry_safe", False))


def _save_execution(kernel: Any, key: str, ordinal: int, result: Mapping[str, Any], op_kind: str) -> None:
    if _is_coordinator_teardown_cancel(kernel, result):
        return
    journal = getattr(kernel, "journal", None)
    if journal is not None and callable(getattr(journal, "get", None)) and callable(getattr(journal, "put", None)):
        exec_key = f"{key}:execution:{ordinal}"
        if journal.get(exec_key) is None:
            journal.put(exec_key, dict(result))
    _checkpoint(kernel, f"{op_kind}:saved")


def _cancelled_fn(kernel: Any):
    coordinator = getattr(kernel, "coordinator", None)
    coord_fn = getattr(coordinator, "cancellation_requested", None) if coordinator is not None else None
    kernel_fn = getattr(kernel, "cancelled", None)
    if not callable(coord_fn) and not callable(kernel_fn):
        return lambda: False
    return lambda: bool((callable(kernel_fn) and kernel_fn()) or (callable(coord_fn) and coord_fn()))


def _scope_spec_to_dict(scope: ScopeGuard) -> dict[str, Any]:
    spec = scope.spec
    return {
        "editable_globs": list(spec.editable_globs),
        "readonly_globs": list(spec.readonly_globs),
        "no_access_globs": list(spec.no_access_globs),
        "allow_executable_agent_config": list(spec.allow_executable_agent_config),
    }


def _execution_id(kernel: Any, op_kind: str, key: str) -> str:
    del op_kind
    archive = getattr(kernel, "archive", None)
    run_id = archive.run_id if archive is not None else "ephemeral"
    return f"{run_id}:{key}"


def _raise_subprocess_failure(
    result: Mapping[str, Any],
    *,
    kernel: Any,
    op_kind: str,
    slot: str,
    key: str,
    timeout_s: float,
    duration_ms: float,
) -> None:
    if result.get("budget_exhausted"):
        raise BudgetExhausted("budget_exhausted")
    cancelled = _cancelled_fn(kernel)
    if result.get("cancelled") or cancelled():
        raise BudgetExhausted("cancelled")
    reason = str(result.get("reason") or "")
    termination = (result.get("execution") or {}).get("termination_reason")
    timed_out = "timeout" in (result.get("status"), reason, termination) or "exceeded its time limit" in reason
    if timed_out:
        kernel.hooks.emit_event(
            kernel.events,
            op_kind=op_kind,
            slot=slot,
            key=key,
            status="timeout",
            duration_ms=duration_ms,
            extra={**kernel.hooks.attribution(op_kind, slot), "timeout_s": timeout_s},
        )
        raise TimeoutError(reason or f"Operation timed out after {timeout_s}s")
    failure_kind = result.get("failure_kind")
    if failure_kind == "StatePermissionError":
        raise StatePermissionError(reason)
    raise ExecutionFailed(dict(result))


def _settle_usage(executor: ProcessExecutor, kernel: Any) -> None:
    meter = getattr(kernel, "meter", None)
    archive = getattr(kernel, "archive", None)
    if meter is not None and archive is not None:
        collect_usage(executor, archive, meter)


def _event_context(kernel: Any, key: str, exec_id: str) -> dict[str, Any] | None:
    archive = getattr(kernel, "archive", None)
    if archive is None:
        return None
    run_id = archive.run_id
    return {
        "run_id": run_id,
        "call_id": key,
        "attempt_id": key.split(":", 1)[0],
        "execution_id": exec_id,
        "trace_id": hashlib.sha256(run_id.encode()).hexdigest()[:32],
        "span_id": hashlib.sha256(exec_id.encode()).hexdigest()[:16],
        "parent_span_id": hashlib.sha256(key.encode()).hexdigest()[:16],
    }


def _collect_execution_artifacts(
    executor: ProcessExecutor, kernel: Any, key: str, exec_id: str, ordinal: int
) -> list[dict[str, Any]]:
    archive = getattr(kernel, "archive", None)
    journal = getattr(kernel, "journal", None)
    exec_dir = getattr(executor, "directory", None)
    if archive is None or journal is None or exec_dir is None:
        return []
    from corsi.substrate.storage._archive_storage import artifact_digest

    exec_path = Path(exec_dir) / hashlib.sha256(exec_id.encode()).hexdigest()
    art_dir = exec_path / "artifacts"
    if not art_dir.is_dir():
        return []
    artifacts = [
        {
            "path": path.relative_to(archive.directory).as_posix(),
            "sha256": artifact_digest(archive.directory, path.relative_to(archive.directory).as_posix()),
        }
        for path in sorted(art_dir.glob("*.json"))
    ]
    if artifacts:
        journal.event(
            f"{key}:artifacts:{ordinal}",
            "runtime_recorded",
            artifacts=artifacts,
            metadata={"call_id": key, "execution_id": exec_id},
        )
    return artifacts


def _resolve_deadline(kernel: Any, key: str, timeout_s: float) -> tuple[float | None, bool]:
    """Return ``(stage_deadline, timing_missing)`` using durable journal state."""
    journal = getattr(kernel, "journal", None)
    run_deadline = getattr(kernel, "deadline", None)
    if journal is None or not callable(getattr(journal, "get", None)):
        return (float(run_deadline) if run_deadline is not None else None), False
    timing = journal.get(f"{key}:deadline")
    if isinstance(timing, Mapping) and "deadline" in timing:
        return timing["deadline"], False
    previous = journal.get(f"{key}:start:0")
    started_at = _wall_time() if previous is None else (
        previous.get("started_at") if isinstance(previous, Mapping) else None
    )
    if type(started_at) not in (int, float) or not math.isfinite(started_at) or started_at <= 0:
        return None, True
    effective = min(started_at + timeout_s, run_deadline if run_deadline is not None else math.inf)
    put = getattr(journal, "put", None)
    if callable(put):
        put(
            f"{key}:deadline",
            {
                "started_at": started_at,
                "effective_timeout": timeout_s,
                "deadline": effective,
            },
        )
    return effective, False


def _record_start(
    kernel: Any,
    key: str,
    ordinal: int,
    exec_id: str,
    workspace: Any = None,
    args: Any = None,
) -> None:
    journal = getattr(kernel, "journal", None)
    if journal is None or not callable(getattr(journal, "get", None)):
        return
    start_key = f"{key}:start:{ordinal}"
    if journal.get(start_key) is not None:
        return
    put = getattr(journal, "put", None)
    if callable(put):
        record: dict[str, Any] = {
            "execution_id": exec_id,
            "ordinal": ordinal,
            "started_at": _wall_time(),
            "workspace": workspace,
        }
        if args is not None:
            record["args"] = encode(args)
        put(start_key, record)


def _record_dead_letter(
    kernel: Any,
    exec_id: str,
    *,
    slot: str,
    key: str,
    result: Mapping[str, Any],
    ordinal: int,
    decision_reason: str,
    excluded: bool,
) -> None:
    ledger = getattr(kernel, "scheduling_ledger", None)
    archive = getattr(kernel, "archive", None)
    if ledger is None or archive is None or not callable(getattr(ledger, "record_dead_letter", None)):
        return
    ledger.record_dead_letter(
        exec_id,
        archive.run_id,
        failure_kind=str(result.get("failure_kind") or result.get("status") or "ExecutionFailed"),
        reason=str(result.get("reason") or decision_reason or "execution failed"),
        retryable=bool(result.get("retryable", False)) and not excluded,
        attempts=ordinal + 1,
        payload={
            "stage": slot,
            "call_key": key,
            "decision_reason": decision_reason,
        },
    )


def _sleep_backoff(kernel: Any, backoff_sec: float, stage_deadline: float | None) -> None:
    remaining = backoff_sec
    if stage_deadline is not None:
        remaining = min(remaining, max(0.0, stage_deadline - _wall_time()))
    cancel_fn = _cancelled_fn(kernel)
    deadline = time.monotonic() + remaining
    while time.monotonic() < deadline:
        if cancel_fn():
            return
        time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))


def _evaluate_retry(
    kernel: Any,
    result: Mapping[str, Any],
    spec: Mapping[str, Any],
    *,
    slot: str,
    role: str,
    ordinal: int,
    max_ordinal: int,
    stage_deadline: float | None,
) -> tuple[bool, str, bool]:
    has_terminal_flag = bool(result.get("fatal") or result.get("cancelled") or result.get("budget_exhausted"))
    if has_terminal_flag or _cancelled_fn(kernel)():
        return False, "terminal_flag", True
    term_reason = (result.get("execution") or {}).get("termination_reason")
    reason_text = str(result.get("reason") or "")
    timeout_states = ("timeout", "timed_out")
    timed_out = (
        result.get("status") in timeout_states
        or reason_text in timeout_states
        or term_reason in timeout_states
        or "exceeded its time limit" in reason_text
    )
    if timed_out:
        return False, "timeout", True
    coordinator = getattr(kernel, "coordinator", None)
    retry_policy = getattr(coordinator, "retry_policy", None) if coordinator is not None else None
    decision_reason = reason_text or str(result.get("status") or "failed")
    excluded = False
    policy_retryable = False
    backoff_sec = 0.0
    if retry_policy is not None and callable(getattr(retry_policy, "classify_result", None)):
        decision = retry_policy.classify_result(result, attempt=ordinal)
        decision_reason = decision.reason
        excluded = decision.reason.startswith("excluded:") or decision.reason == "working_limit"
        policy_retryable = bool(decision.retryable)
        backoff_sec = float(getattr(decision, "backoff_sec", 0.0) or 0.0)
    retry_allowed = (
        not excluded
        and (term_reason == "scheduler_exited" or bool(result.get("retryable")) or policy_retryable)
        and _spec_retry_safe(spec)
        and can_retry_external_worker(kernel, slot, role, spec)
    )
    if retry_allowed and ordinal < max_ordinal:
        if stage_deadline is None or _wall_time() < stage_deadline:
            if backoff_sec > 0:
                _sleep_backoff(kernel, backoff_sec, stage_deadline)
                if _cancelled_fn(kernel)() or (stage_deadline is not None and _wall_time() >= stage_deadline):
                    return False, decision_reason, excluded
            return True, decision_reason, excluded
    return False, decision_reason, excluded


def _max_retries(kernel: Any) -> int:
    cfg = getattr(kernel, "config", None) or {}
    raw = cfg.get("max_retries", 0)
    return max(0, int(raw)) if isinstance(raw, int) else 0


def _prepare_read_exec(
    kernel: Any,
    key: str,
    spec: Mapping[str, Any],
    *,
    method: str,
    request: Any,
    ctx: OperatorContext,
    role: str,
    timeout_s: float,
    snapshot_id: str | None = None,
    ordinal: int = 0,
    history_service: Any = None,
) -> tuple[ProcessExecutor, tuple[Any, ...], dict[str, Any]]:
    executor = _get_executor(kernel)
    exec_id = f"{_execution_id(kernel, 'compute', key)}:{ordinal}"
    model_cfg = _build_subprocess_model_config(
        kernel, role=role, key=key, snapshot_id=snapshot_id, spec_override=spec, execution_id=exec_id
    )
    trainer_cfg = _build_subprocess_trainer_config(
        kernel, role=role, key=key, snapshot_id=snapshot_id, execution_id=exec_id
    )
    environment = kernel.component_environment(role) if hasattr(kernel, "component_environment") else None
    event_ctx = _event_context(kernel, key, exec_id)
    args = (exec_id, dict(spec), method, [request, _wire_context(ctx)])
    kwargs: dict[str, Any] = {
        "timeout": timeout_s,
        "deadline": getattr(kernel, "deadline", None),
        "model": model_cfg,
        "trainer": trainer_cfg,
        "state_service": StateService(kernel.run_state, role),
        "cancelled": _cancelled_fn(kernel),
    }
    if history_service is not None:
        kwargs["history_service"] = history_service
    if environment:
        kwargs["environment"] = environment
    if event_ctx is not None:
        kwargs["event_context"] = event_ctx
    return executor, args, kwargs


def _finish_read_exec(
    result: Mapping[str, Any],
    *,
    kernel: Any,
    slot: str,
    key: str,
    timeout_s: float,
    started: float,
) -> Any:
    duration_ms = (time.perf_counter() - started) * 1000.0
    if result.get("status") != "completed":
        _raise_subprocess_failure(
            result,
            kernel=kernel,
            op_kind="compute",
            slot=slot,
            key=key,
            timeout_s=timeout_s,
            duration_ms=duration_ms,
        )
    return decode(result["value"])


def execute_read_subprocess(
    kernel: Any,
    key: str,
    spec: Mapping[str, Any],
    *,
    method: str,
    request: Any,
    ctx: OperatorContext,
    role: str,
    slot: str,
    timeout_s: float,
    snapshot_id: str | None = None,
    history_service: Any = None,
) -> Any:
    steps = execute_read_subprocess_steps(
        kernel,
        key,
        spec,
        method=method,
        request=request,
        ctx=ctx,
        role=role,
        slot=slot,
        timeout_s=timeout_s,
        snapshot_id=snapshot_id,
        history_service=history_service,
    )
    executor = _get_executor(kernel)
    try:
        req = next(steps)
        while True:
            res = executor.execute(*req.args, **req.kwargs)
            req = steps.send(res)
    except StopIteration as completed:
        return completed.value


def execute_read_subprocess_steps(
    kernel: Any,
    key: str,
    spec: Mapping[str, Any],
    *,
    method: str,
    request: Any,
    ctx: OperatorContext,
    role: str,
    slot: str,
    timeout_s: float,
    snapshot_id: str | None = None,
    history_service: Any = None,
):
    max_ordinal = _max_retries(kernel)
    stage_deadline, timing_missing = _resolve_deadline(kernel, key, timeout_s)
    result: Mapping[str, Any] = {"status": "failed", "reason": "No execution attempt ran"}
    started = time.perf_counter()
    for ordinal in range(max_ordinal + 1):
        executor, args, kwargs = _prepare_read_exec(
            kernel,
            key,
            spec,
            method=method,
            request=request,
            ctx=ctx,
            role=role,
            timeout_s=timeout_s,
            snapshot_id=snapshot_id,
            ordinal=ordinal,
            history_service=history_service,
        )
        if stage_deadline is not None:
            kwargs["deadline"] = stage_deadline
        exec_id = args[0]
        started = time.perf_counter()
        replayed_saved = False
        try:
            saved_exec = _load_execution(kernel, key, ordinal)
            if saved_exec is not None:
                result = saved_exec
                replayed_saved = True
            else:
                journal = getattr(kernel, "journal", None)
                started_rec = (
                    journal.get(f"{key}:start:{ordinal}")
                    if journal is not None and callable(getattr(journal, "get", None))
                    else None
                )
                fresh = started_rec is None
                recovered = executor.recover(exec_id) if callable(getattr(executor, "recover", None)) else None
                if recovered is not None:
                    result = recovered
                elif timing_missing:
                    raise ExecutionUncertain("Stage start time cannot be established")
                elif stage_deadline is not None and _wall_time() >= stage_deadline:
                    raise TimeoutError("Stage deadline reached")
                elif not fresh:
                    result = {
                        "execution_id": exec_id,
                        "status": "failed",
                        "reason": "Launch was not confirmed",
                        "retryable": True,
                    }
                else:
                    _record_start(kernel, key, ordinal, exec_id, args=args[3])
                    _checkpoint(kernel, f"{slot}:started")
                    result = yield ExecutionRequest(args, kwargs)
                _save_execution(kernel, key, ordinal, result, "compute")
        finally:
            _settle_usage(executor, kernel)
            _collect_execution_artifacts(executor, kernel, key, exec_id, ordinal)
        if result.get("status") == "completed":
            break
        if timing_missing:
            raise ExecutionUncertain("Stage start time cannot be established")
        should_retry, decision_reason, excluded = _evaluate_retry(
            kernel,
            result,
            spec,
            slot=slot,
            role=role,
            ordinal=ordinal,
            max_ordinal=max_ordinal,
            stage_deadline=stage_deadline,
        )
        if should_retry:
            continue
        is_stop = result.get("budget_exhausted") or result.get("cancelled") or _cancelled_fn(kernel)()
        if not is_stop and not replayed_saved:
            _record_dead_letter(
                kernel,
                exec_id,
                slot=slot,
                key=key,
                result=result,
                ordinal=ordinal,
                decision_reason=decision_reason,
                excluded=excluded,
            )
        break
    return _finish_read_exec(result, kernel=kernel, slot=slot, key=key, timeout_s=timeout_s, started=started)


def _release_workspace(kernel: Any, lease_id: str | None) -> None:
    if not lease_id:
        return
    if kernel.snapshots.workspaces.get_lease(lease_id) is None:
        return
    from corsi.kernel.runtime import archive_workspace_artifacts

    kernel.snapshots.release_workspace(
        lease_id,
        archive_callback=lambda ws_dir, lease: archive_workspace_artifacts(kernel.archive, ws_dir, lease),
    )


@dataclass(frozen=True)
class _PreparedEditExec:
    executor: ProcessExecutor
    args: tuple[Any, ...]
    kwargs: dict[str, Any]
    ws_path: Path
    lease_id: str | None
    tmp_ctx: tempfile.TemporaryDirectory[str] | None
    recovered: Mapping[str, Any] | None


def _prepare_edit_exec(
    kernel: Any,
    key: str,
    spec: Mapping[str, Any],
    *,
    parent_snap: Snapshot,
    effective_scope: ScopeGuard,
    workspace_policy: Mapping[str, Any],
    request: Any,
    ctx: OperatorContext,
    timeout_s: float,
    ordinal: int = 0,
    recovered_override: Mapping[str, Any] | None = None,
    saved_completed: bool = False,
    history_service: Any = None,
) -> _PreparedEditExec:
    executor = _get_executor(kernel)
    exec_id = f"{_execution_id(kernel, 'edit', key)}:{ordinal}"
    recovered = (
        recovered_override
        if recovered_override is not None
        else (executor.recover(exec_id) if callable(getattr(executor, "recover", None)) else None)
    )
    model_cfg = _build_subprocess_model_config(
        kernel,
        role="optimize",
        key=key,
        snapshot_id=parent_snap.snapshot_id,
        spec_override=spec,
        execution_id=exec_id,
    )
    trainer_cfg = _build_subprocess_trainer_config(
        kernel,
        role="optimize",
        key=key,
        snapshot_id=parent_snap.snapshot_id,
        execution_id=exec_id,
    )
    scope_dict = _scope_spec_to_dict(effective_scope)
    archive = getattr(kernel, "archive", None)
    use_managed_ws = (
        archive is not None and callable(getattr(kernel.snapshots, "provision_workspace", None))
    )
    lease_id: str | None = None
    tmp_ctx: tempfile.TemporaryDirectory[str] | None = None
    recovered_ok = saved_completed or (recovered is not None and recovered.get("status") == "completed")
    if use_managed_ws:
        lease_id = hashlib.sha256(exec_id.encode("utf-8")).hexdigest()
        existing = kernel.snapshots.workspaces.get_lease(lease_id)
        existing_path = getattr(existing, "path", None) if existing is not None else None
        lease_live = existing is not None and existing.state in ("provisioning", "active", "releasing")
        has_dir = bool(existing_path) and Path(existing_path).is_dir()
        if recovered_ok and lease_live and has_dir:
            ws_path = Path(existing_path)
        elif recovered_ok:
            raise ExecutionUncertain("Completed edit workspace is unavailable for recovery")
        else:
            if lease_live:
                _release_workspace(kernel, lease_id)
            managed = kernel.snapshots.provision_workspace(
                parent_snap,
                effective_scope,
                workspace_parent=Path(archive.directory) / "workspaces",
                lease_id=lease_id,
                execution_id=exec_id,
            )
            ws_path = managed.path
    elif recovered_ok:
        raise ExecutionUncertain("Completed edit workspace is unavailable for recovery")
    else:
        tmp_ctx = tempfile.TemporaryDirectory(prefix="corsi-edit-")
        ws_path = Path(tmp_ctx.name) / "workspace"
        ws_path.mkdir(parents=True, exist_ok=True)
        visible = kernel.snapshots.view(parent_snap, effective_scope)
        for rel_path, content in visible.files.items():
            dest = ws_path / rel_path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(content)

    workspace_payload: dict[str, Any] = {
        "path": str(ws_path),
        "parent_id": parent_snap.snapshot_id,
        "scope": scope_dict,
    }
    if lease_id is not None:
        workspace_payload["lease_id"] = lease_id
    if workspace_policy:
        workspace_payload["policy"] = dict(workspace_policy)

    kwargs: dict[str, Any] = {
        "timeout": timeout_s,
        "deadline": getattr(kernel, "deadline", None),
        "workspace": workspace_payload,
        "model": model_cfg,
        "trainer": trainer_cfg,
        "state_service": StateService(kernel.run_state, "optimize"),
        "cancelled": _cancelled_fn(kernel),
    }
    environment = kernel.component_environment("optimize") if hasattr(kernel, "component_environment") else None
    event_ctx = _event_context(kernel, key, exec_id)
    session_service = getattr(kernel, "session_service", None)
    if session_service is not None:
        kwargs["session_service"] = session_service
    if history_service is not None:
        kwargs["history_service"] = history_service
    if environment:
        kwargs["environment"] = environment
    if event_ctx is not None:
        kwargs["event_context"] = event_ctx
    args = (exec_id, dict(spec), "edit", [None, request, _wire_context(ctx)])
    return _PreparedEditExec(
        executor=executor,
        args=args,
        kwargs=kwargs,
        ws_path=ws_path,
        lease_id=lease_id,
        tmp_ctx=tmp_ctx,
        recovered=recovered,
    )


def _extract_tool_artifacts(spec: Mapping[str, Any], artifacts: list[dict[str, Any]]) -> tuple[dict[str, Any], ...]:
    cfg = spec.get("config") if isinstance(spec.get("config"), Mapping) else {}
    if not isinstance(cfg, Mapping) or not cfg.get("benchmark_tools"):
        return ()
    try:
        from corsi.kernel.runtime import operator_class

        if not getattr(operator_class(dict(spec)), "benchmark_tools_for_filter", True):
            return ()
    except (ImportError, KeyError, ValueError, TypeError, AttributeError):
        pass
    return tuple(
        ref
        for ref in artifacts
        if Path(ref["path"]).name.startswith("benchmark-tool-") and Path(ref["path"]).name.endswith("-result.json")
    )


def _finish_edit_exec(
    result: Mapping[str, Any],
    *,
    kernel: Any,
    key: str,
    spec: Mapping[str, Any],
    parent_snap: Snapshot,
    effective_scope: ScopeGuard,
    ws_path: Path,
    lease_id: str | None,
    slot: str,
    timeout_s: float,
    validate_fn: Any,
    started: float,
    artifacts: list[dict[str, Any]] | None = None,
) -> tuple[Any, Any]:
    duration_ms = (time.perf_counter() - started) * 1000.0
    if result.get("status") != "completed":
        _raise_subprocess_failure(
            result,
            kernel=kernel,
            op_kind="edit",
            slot=slot,
            key=key,
            timeout_s=timeout_s,
            duration_ms=duration_ms,
        )
    receipt = decode(result["value"])
    if receipt is None:
        receipt = EditReceipt(summary="")
    tool_artifacts = _extract_tool_artifacts(spec, artifacts or [])
    if tool_artifacts and isinstance(receipt, EditReceipt):
        receipt = replace(receipt, tool_artifacts=tool_artifacts)
    cand_result = kernel.snapshots.create_candidate(
        parent_snap,
        CandidateDirectory(
            ws_path,
            parent_snap.snapshot_id,
            effective_scope,
            lease_id=lease_id,
        ),
        validate=validate_fn,
    )
    return cand_result, receipt


def execute_edit_subprocess(
    kernel: Any,
    key: str,
    spec: Mapping[str, Any],
    *,
    parent_snap: Snapshot,
    effective_scope: ScopeGuard,
    workspace_policy: Mapping[str, Any],
    request: Any,
    ctx: OperatorContext,
    slot: str,
    timeout_s: float,
    validate_fn: Any,
    history_service: Any = None,
    cleanup_out: list[Any] | None = None,
) -> tuple[Any, Any]:
    steps = execute_edit_subprocess_steps(
        kernel,
        key,
        spec,
        parent_snap=parent_snap,
        effective_scope=effective_scope,
        workspace_policy=workspace_policy,
        request=request,
        ctx=ctx,
        slot=slot,
        timeout_s=timeout_s,
        validate_fn=validate_fn,
        history_service=history_service,
        cleanup_out=cleanup_out,
    )
    executor = _get_executor(kernel)
    try:
        req = next(steps)
        while True:
            res = executor.execute(*req.args, **req.kwargs)
            req = steps.send(res)
    except StopIteration as completed:
        return completed.value


def execute_edit_subprocess_steps(
    kernel: Any,
    key: str,
    spec: Mapping[str, Any],
    *,
    parent_snap: Snapshot,
    effective_scope: ScopeGuard,
    workspace_policy: Mapping[str, Any],
    request: Any,
    ctx: OperatorContext,
    slot: str,
    timeout_s: float,
    validate_fn: Any,
    history_service: Any = None,
    cleanup_out: list[Any] | None = None,
):
    max_ordinal = _max_retries(kernel)
    stage_deadline, timing_missing = _resolve_deadline(kernel, key, timeout_s)
    for ordinal in range(max_ordinal + 1):
        saved_exec = _load_execution(kernel, key, ordinal)
        replayed_saved = saved_exec is not None
        if saved_exec is not None and saved_exec.get("status") != "completed":
            result = saved_exec
            if timing_missing:
                raise ExecutionUncertain("Stage start time cannot be established")
            should_retry, _decision_reason, _excluded = _evaluate_retry(
                kernel,
                result,
                spec,
                slot=slot,
                role="optimize",
                ordinal=ordinal,
                max_ordinal=max_ordinal,
                stage_deadline=stage_deadline,
            )
            if should_retry:
                continue
            return _finish_edit_exec(
                result,
                kernel=kernel,
                key=key,
                spec=spec,
                parent_snap=parent_snap,
                effective_scope=effective_scope,
                ws_path=Path("."),
                lease_id=None,
                slot=slot,
                timeout_s=timeout_s,
                validate_fn=validate_fn,
                started=time.perf_counter(),
                artifacts=(),
            )
        pre_recovered = None
        if saved_exec is None:
            pre_executor = _get_executor(kernel)
            pre_exec_id = f"{_execution_id(kernel, 'edit', key)}:{ordinal}"
            journal = getattr(kernel, "journal", None)
            started_rec = (
                journal.get(f"{key}:start:{ordinal}")
                if journal is not None and callable(getattr(journal, "get", None))
                else None
            )
            fresh = started_rec is None
            pre_recovered = (
                pre_executor.recover(pre_exec_id)
                if callable(getattr(pre_executor, "recover", None))
                else None
            )
            if not fresh and pre_recovered is None:
                if timing_missing:
                    raise ExecutionUncertain("Stage start time cannot be established")
                if stage_deadline is not None and _wall_time() >= stage_deadline:
                    raise TimeoutError("Stage deadline reached")
                result = {
                    "execution_id": pre_exec_id,
                    "status": "failed",
                    "reason": "Launch was not confirmed",
                    "retryable": True,
                }
                _save_execution(kernel, key, ordinal, result, "edit")
                if timing_missing:
                    raise ExecutionUncertain("Stage start time cannot be established")
                should_retry, decision_reason, excluded = _evaluate_retry(
                    kernel,
                    result,
                    spec,
                    slot=slot,
                    role="optimize",
                    ordinal=ordinal,
                    max_ordinal=max_ordinal,
                    stage_deadline=stage_deadline,
                )
                if should_retry:
                    continue
                is_stop = result.get("budget_exhausted") or result.get("cancelled") or _cancelled_fn(kernel)()
                if not is_stop:
                    _record_dead_letter(
                        kernel,
                        pre_exec_id,
                        slot=slot,
                        key=key,
                        result=result,
                        ordinal=ordinal,
                        decision_reason=decision_reason,
                        excluded=excluded,
                    )
                return _finish_edit_exec(
                    result,
                    kernel=kernel,
                    key=key,
                    spec=spec,
                    parent_snap=parent_snap,
                    effective_scope=effective_scope,
                    ws_path=Path("."),
                    lease_id=None,
                    slot=slot,
                    timeout_s=timeout_s,
                    validate_fn=validate_fn,
                    started=time.perf_counter(),
                    artifacts=(),
                )
        prep = _prepare_edit_exec(
            kernel,
            key,
            spec,
            parent_snap=parent_snap,
            effective_scope=effective_scope,
            workspace_policy=workspace_policy,
            request=request,
            ctx=ctx,
            timeout_s=timeout_s,
            ordinal=ordinal,
            recovered_override=pre_recovered,
            saved_completed=saved_exec is not None,
            history_service=history_service,
        )
        executor = prep.executor
        args = prep.args
        kwargs = prep.kwargs
        ws_path = prep.ws_path
        lease_id = prep.lease_id
        tmp_ctx = prep.tmp_ctx
        recovered = prep.recovered
        if stage_deadline is not None:
            kwargs["deadline"] = stage_deadline
        exec_id = args[0]
        started = time.perf_counter()
        uncertain = False
        keep_workspace = False
        handoff_cleanup = False
        artifacts: tuple[dict[str, str], ...] = ()

        def _cleanup_ws(_lease_id=lease_id, _tmp_ctx=tmp_ctx) -> None:
            if _lease_id is not None:
                _release_workspace(kernel, _lease_id)
            if _tmp_ctx is not None:
                _tmp_ctx.cleanup()

        try:
            if saved_exec is not None:
                result = saved_exec
            elif recovered is not None:
                result = recovered
                _save_execution(kernel, key, ordinal, result, "edit")
            else:
                if timing_missing:
                    raise ExecutionUncertain("Stage start time cannot be established")
                if stage_deadline is not None and _wall_time() >= stage_deadline:
                    raise TimeoutError("Stage deadline reached")
                _record_start(kernel, key, ordinal, exec_id, workspace=kwargs.get("workspace"), args=args[3])
                _checkpoint(kernel, f"{slot}:started")
                result = yield ExecutionRequest(args, kwargs)
                if _is_coordinator_teardown_cancel(kernel, result):
                    keep_workspace = True
                _save_execution(kernel, key, ordinal, result, "edit")
            if result.get("status") != "completed":
                if timing_missing:
                    raise ExecutionUncertain("Stage start time cannot be established")
                should_retry, decision_reason, excluded = _evaluate_retry(
                    kernel,
                    result,
                    spec,
                    slot=slot,
                    role="optimize",
                    ordinal=ordinal,
                    max_ordinal=max_ordinal,
                    stage_deadline=stage_deadline,
                )
                if should_retry:
                    continue
                is_stop = result.get("budget_exhausted") or result.get("cancelled") or _cancelled_fn(kernel)()
                if not is_stop and not replayed_saved:
                    _record_dead_letter(
                        kernel,
                        exec_id,
                        slot=slot,
                        key=key,
                        result=result,
                        ordinal=ordinal,
                        decision_reason=decision_reason,
                        excluded=excluded,
                    )
            artifacts = _collect_execution_artifacts(executor, kernel, key, exec_id, ordinal)
            finished = _finish_edit_exec(
                result,
                kernel=kernel,
                key=key,
                spec=spec,
                parent_snap=parent_snap,
                effective_scope=effective_scope,
                ws_path=ws_path,
                lease_id=lease_id,
                slot=slot,
                timeout_s=timeout_s,
                validate_fn=validate_fn,
                started=started,
                artifacts=artifacts,
            )
            if cleanup_out is not None and result.get("status") == "completed":
                cleanup_out.append(_cleanup_ws)
                handoff_cleanup = True
            return finished
        except ExecutionUncertain:
            uncertain = True
            keep_workspace = True
            raise
        except GeneratorExit:
            keep_workspace = True
            raise
        finally:
            _settle_usage(executor, kernel)
            if not uncertain:
                if not artifacts:
                    _collect_execution_artifacts(executor, kernel, key, exec_id, ordinal)
                if not handoff_cleanup and not keep_workspace:
                    _cleanup_ws()
    raise RuntimeError("Edit subprocess retry loop terminated without a result")
