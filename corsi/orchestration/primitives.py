# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Orthogonal kernel primitive helpers backing OrchestrationRuntime."""

from __future__ import annotations

import hashlib
import inspect
import json
import tempfile
import time
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, is_dataclass, replace
from pathlib import Path
from typing import Any

from corsi.contracts.evaluation import RolloutBatch
from corsi.contracts.interfaces import (
    DiagnoseOperator,
    FilterOperator,
    GateOperator,
    OptimizeOperator,
    RolloutOperator,
    SelectOperator,
    StatePermissionError,
)
from corsi.contracts.models import (
    ArtifactRef,
    CandidateRecord,
    Decision,
    DecisionSummary,
    DiagnoseInput,
    EditReceipt,
    FileAccess,
    FilterInput,
    GateInput,
    OpSpec,
    RolloutInput,
    RolloutPlan,
    ScopeSpec,
    SelectInput,
    Snapshot,
    TaskPoolRef,
    TrainTask,
)
from corsi.contracts.validation import InvalidEvaluationResult, InvalidOperatorOutput
from corsi.kernel.dispatch.worker import ExecutionFailed, decode, encode
from corsi.orchestration.capabilities import (
    _build_operator_context,
    _commit_slot_state_if_present,
    _derive_operator_spec,
    _extract_insights,
    _resolve_direction,
    build_comparison_inputs,
    build_history_service,
    deterministic_rng,
    flush_in_process_artifacts,
    infer_role,
    resolve_artifact_refs,
    verify_benchmark_tool_artifacts,
)
from corsi.orchestration.subprocess_exec import (
    _wire_context,
    execute_edit_subprocess,
    execute_edit_subprocess_steps,
    execute_read_subprocess,
    execute_read_subprocess_steps,
)
from corsi.substrate.metering.llm_meter import BudgetExhausted
from corsi.substrate.storage.decontaminate import DecontaminationGuard
from corsi.substrate.storage.scope_guard import ScopeGuard, _pattern_probes, validate_subscope_containment
from corsi.substrate.storage.snapshot_store import CandidateDirectory

__all__ = [
    "_resolve_direction",
    "deterministic_rng",
    "infer_role",
    "run_compute",
    "run_compute_steps",
    "run_edit",
    "run_edit_steps",
    "run_map_ops",
    "run_retain",
    "run_rollout",
    "run_select_final_on_val",
]


def _check_not_cancelled(kernel: Any) -> None:
    stop_fn = getattr(kernel, "stop_reason", None)
    if callable(stop_fn):
        stop = stop_fn()
        if stop:
            raise BudgetExhausted(str(stop))
    else:
        internal_stop = getattr(kernel, "_stop", None)
        if callable(internal_stop):
            stop = internal_stop()
            if stop:
                raise BudgetExhausted(str(stop))
    cancelled = getattr(kernel, "cancelled", None)
    if callable(cancelled) and cancelled():
        raise BudgetExhausted("cancelled")
    coordinator = getattr(kernel, "coordinator", None)
    if coordinator is not None:
        coord_cancel = getattr(coordinator, "cancellation_requested", None)
        if callable(coord_cancel) and coord_cancel():
            raise BudgetExhausted("cancelled")


def _invoke_read_operator(operator: object, request: object, ctx: Any) -> Any:
    from corsi.contracts.interfaces import resolve_operator_method

    method = resolve_operator_method(operator, "run")
    if method is not None:
        return method(request, ctx)
    if callable(operator):
        return operator(request, ctx)
    raise TypeError(f"Operator {type(operator).__name__} is not callable and has no run()")


def _invoke_edit_operator(editor: object, workspace: Any, request: object, ctx: Any) -> Any:
    from corsi.contracts.interfaces import resolve_operator_method

    method = resolve_operator_method(editor, "edit")
    if method is not None:
        return method(workspace, request, ctx)
    raise TypeError(f"Editor {type(editor).__name__} has no callable edit() or optimize()")


def _validate_call_key(key: str) -> str:
    if not isinstance(key, str) or not key or key.startswith("runtime:"):
        raise ValueError("Expected a nonempty logical submission key")
    return key


def _load_cached(kernel: Any, cache_key: str) -> tuple[bool, Any]:
    saved = kernel.journal.get(cache_key)
    if saved is None:
        return False, None
    return True, decode(saved.get("value"))


_DETERMINISTIC_CALL_ERRORS = (
    InvalidOperatorOutput,
    InvalidEvaluationResult,
    ExecutionFailed,
    StatePermissionError,
)


def _checkpoint(kernel: Any, label: str) -> None:
    cb = getattr(kernel, "checkpoint", None)
    if callable(cb):
        cb(label)


def _resolve_call_attempt_id(archive: Any, key: str) -> str | None:
    candidates: list[str] = []
    if ":" in key:
        candidates.append(key.rsplit(":", 1)[0])
    if key.count(":") >= 2:
        candidates.append(key.rsplit(":", 2)[-2])
    if ":" in key:
        candidates.append(key.split(":", 1)[0])
    candidates.append(key)
    for cand in candidates:
        if cand and archive.get(f"{cand}:start") is not None:
            return cand
    return None


def _save_call_terminal(
    kernel: Any,
    key: str,
    status: str,
    *,
    value: Any = None,
    error: dict[str, Any] | None = None,
    stage: str | None = None,
    op_kind: str = "compute",
    snapshot_id: str | None = None,
) -> None:
    stage_val = (stage or op_kind).rsplit(".", 1)[-1]
    if op_kind == "edit" and stage_val == "edit":
        stage_val = "optimize"
    journal = getattr(kernel, "journal", None)
    archive = getattr(kernel, "archive", None)
    if journal is not None and callable(getattr(journal, "get", None)) and callable(getattr(journal, "put", None)):
        term_key = f"call:{key}:terminal"
        if journal.get(term_key) is None:
            payload: dict[str, Any] = {"status": status, "op_kind": op_kind}
            if stage_val:
                payload["stage"] = stage_val
            if value is not None:
                payload["value"] = value
            if error is not None:
                payload["error"] = error
            journal.put(term_key, payload)
    if journal is not None and archive is not None and callable(getattr(journal, "event", None)):
        event_key = f"{key}:call-result"
        attempt_id = _resolve_call_attempt_id(archive, key)
        if attempt_id is not None and archive.get(event_key) is None:
            metadata: dict[str, Any] = {"stage": stage_val or op_kind, "op_kind": op_kind}
            if snapshot_id is not None:
                metadata["snapshot_id"] = snapshot_id
            term_rec = archive.get(f"runtime:call:{key}:terminal")
            term_artifacts = list((term_rec.get("event") or {}).get("artifacts") or ()) if term_rec else []
            op_artifacts: list[dict[str, Any]] = []
            seen_paths = {a.get("path") for a in term_artifacts if isinstance(a, Mapping)}
            ordinal = 0
            while True:
                found = archive.get(f"{key}:artifacts:{ordinal}")
                if found is None:
                    break
                for ref in (found.get("event") or {}).get("artifacts") or ():
                    path = ref.get("path") if isinstance(ref, Mapping) else None
                    if path not in seen_paths:
                        op_artifacts.append(ref)
                        seen_paths.add(path)
                ordinal += 1
            event_kwargs: dict[str, Any] = {
                "call_id": key,
                "attempt_id": attempt_id,
                "status": status,
                "artifacts": [*term_artifacts, *op_artifacts],
                "metadata": metadata,
            }
            if status == "failed":
                err_dict = error or {}
                category = err_dict.get("category")
                event_kwargs["failure_kind"] = "infrastructure" if category == "ExecutionFailed" else "operator"
                event_kwargs["reason"] = str(err_dict.get("reason") or "call failed")
            journal.event(event_key, "call_result", **event_kwargs)


def _record_failure_terminal(
    kernel: Any,
    key: str,
    exc: BaseException,
    *,
    stage: str | None,
    op_kind: str,
) -> None:
    from corsi.substrate.storage.snapshot_store import ScopeViolation

    if not isinstance(exc, (*_DETERMINISTIC_CALL_ERRORS, ScopeViolation)):
        return
    error: dict[str, Any] = {
        "category": type(exc).__name__,
        "reason": str(exc),
    }
    if isinstance(exc, ExecutionFailed):
        error["result"] = encode(exc.result)
    elif isinstance(exc, ScopeViolation):
        error["paths"] = list(getattr(exc, "paths", ()) or ())
        error["unmanaged_paths"] = list(getattr(exc, "unmanaged_paths", ()) or ())
    _save_call_terminal(kernel, key, "failed", error=error, stage=stage, op_kind=op_kind)


def _replay_terminal_failure(kernel: Any, key: str) -> None:
    from corsi.substrate.storage.snapshot_store import ScopeViolation

    journal = getattr(kernel, "journal", None)
    if journal is None or not callable(getattr(journal, "get", None)):
        return
    saved = journal.get(f"call:{key}:terminal")
    if not isinstance(saved, Mapping) or saved.get("status") != "failed":
        return
    err = saved.get("error") if isinstance(saved.get("error"), Mapping) else {}
    category = err.get("category")
    reason = str(err.get("reason") or "call failed")
    if category == "InvalidOperatorOutput":
        raise InvalidOperatorOutput(reason)
    if category == "InvalidEvaluationResult":
        raise InvalidEvaluationResult(reason)
    if category == "StatePermissionError":
        raise StatePermissionError(reason)
    if category == "ScopeViolation":
        raw_paths = err.get("paths")
        paths = tuple(raw_paths) if isinstance(raw_paths, list) else ((reason,) if reason else ())
        raw_unmanaged = err.get("unmanaged_paths")
        unmanaged = tuple(raw_unmanaged) if isinstance(raw_unmanaged, list) else ()
        raise ScopeViolation(paths, violations=(), unmanaged_paths=unmanaged)
    if category == "ExecutionFailed":
        raw_res = err.get("result")
        res = decode(raw_res) if raw_res is not None else {"status": "failed", "reason": reason}
        raise ExecutionFailed(dict(res) if isinstance(res, Mapping) else {"status": "failed", "reason": reason})


def _store_cached(kernel: Any, cache_key: str, value: Any) -> None:
    kernel.journal.put(cache_key, {"value": encode(value)})


def _extract_metric_value(metrics: Mapping[str, Any] | None, primary_metric: str | None) -> float | None:
    if not isinstance(metrics, Mapping) or not metrics:
        return None
    if primary_metric is not None and primary_metric in metrics:
        raw = metrics.get(primary_metric)
    elif primary_metric is not None:
        return None
    else:
        raw = next(iter(metrics.values()), None)
    if raw is None:
        return None
    return float(raw)


def _try_load_reusable_train_report(archive: Any, eval_id: str, snapshot_id: str) -> Mapping[str, Any] | None:
    if archive is None or not eval_id:
        return None
    from corsi.kernel.evaluation.evaluation_records import EvaluationRecorder

    loaded = EvaluationRecorder(archive).load(eval_id)
    if not loaded or loaded[-1].get("kind") != "report":
        return None
    report = loaded[-1].get("report")
    if not isinstance(report, Mapping):
        return None
    if report.get("complete") is True and report.get("split") == "train" and report.get("snapshot_id") == snapshot_id:
        return report
    return None


@dataclass(frozen=True)
class _ReadCallEnrichment:
    request: Any
    extra_inputs: dict[str, Any]
    experiences: tuple[dict, ...]
    change_history: tuple[Any, ...]
    history_service: Any
    as_stage: bool


@dataclass(frozen=True)
class _PreparedReadOp:
    operator: Any
    spec_input: dict[str, Any] | None
    eff_role: str
    eff_slot: str
    timeout_s: float
    ctx: Any
    request: Any
    history_service: Any
    artifact_collector: list[dict[str, str]]
    exec_mode: str


def _enrich_read_call(
    kernel: Any,
    key: str,
    operator: Any,
    request: Any,
    *,
    role: str,
    slot: str,
    snapshot_id: str | None,
) -> _ReadCallEnrichment:
    """Enrich typed request envelopes and resolve legacy-bridge capabilities."""
    extra_inputs: dict[str, Any] = {}
    experiences: tuple[dict, ...] = ()
    change_history: tuple[Any, ...] = ()
    history_service: Any | None = None
    op_cls = operator if isinstance(operator, type) else type(operator)
    as_stage = isinstance(
        operator, (SelectOperator, RolloutOperator, DiagnoseOperator, FilterOperator, GateOperator)
    )
    raw_extra = getattr(request, "extra", None)
    if isinstance(raw_extra, Mapping) and raw_extra:
        resolved_extra = resolve_artifact_refs(kernel, key, raw_extra)
        extra_inputs.update(resolved_extra)
        if hasattr(request, "extra") and resolved_extra != dict(raw_extra):
            request = replace(request, extra=resolved_extra)

    if role == "rollout" and isinstance(request, RolloutInput):
        tasks = request.tasks
        cached = request.cached_results
        if tasks is None and hasattr(kernel, "tasks"):
            tasks = tuple(
                TrainTask(t.task_id, json.dumps(t.public_input))
                for t in kernel.tasks
                if getattr(t, "split", "train") == "train"
            )
        if cached is None and callable(getattr(kernel, "cached_rollouts", None)):
            archive = getattr(kernel, "archive", None)
            if archive is not None:
                from corsi.kernel.evaluation.evaluation_records import EvaluationRecorder

                loaded = EvaluationRecorder(archive).load("baseline")
                if loaded:
                    cached = kernel.cached_rollouts(request.parent_id, loaded[-1]["report"])
        if tasks != request.tasks or cached != request.cached_results:
            request = replace(request, tasks=tasks, cached_results=cached)

    elif role == "diagnose" and isinstance(request, DiagnoseInput):
        limited = bool(getattr(op_cls, "train_only_context", False))
        if not limited and callable(getattr(kernel, "experiences", None)):
            experiences = tuple(kernel.experiences())
        parent_id = getattr(request.parent, "snapshot_id", snapshot_id)
        history_service = build_history_service(
            kernel,
            key,
            role="diagnose",
            slot=slot,
            operator=operator,
            parent_id=parent_id,
            effective_scope=getattr(kernel, "scope", None),
            experiences=experiences,
        )

    elif role == "filter" and isinstance(request, FilterInput):
        cand_id = getattr(request.candidate, "snapshot_id", snapshot_id)
        parent_id = getattr(request.parent, "snapshot_id", None)
        if getattr(op_cls, "comparison_inputs", False) and cand_id:
            extra_inputs.update(
                build_comparison_inputs(
                    kernel,
                    slot,
                    role,
                    candidate_id=cand_id,
                    parent_id=parent_id,
                    extras=extra_inputs,
                )
            )
        if "tool_artifacts" in extra_inputs and "benchmark_tool_receipts" not in extra_inputs:
            extra_inputs["benchmark_tool_receipts"] = verify_benchmark_tool_artifacts(
                kernel, extra_inputs["tool_artifacts"]
            )
        hist_in = extra_inputs.get("history")
        if hist_in is not None and callable(getattr(kernel, "change_history", None)):
            change_history = tuple(kernel.change_history(hist_in))

    elif role == "gate" and isinstance(request, GateInput):
        cand_val = request.candidate_val
        parent_val = request.parent_val
        cand_has_items = isinstance(cand_val, Mapping) and "items" in cand_val
        parent_has_items = isinstance(parent_val, Mapping) and "items" in parent_val
        if cand_has_items or parent_has_items:
            from corsi.contracts.evaluation import validate_comparable
            from corsi.contracts.validation import validate_train_feedback
            from corsi.kernel.evaluation.evaluator import operator_feedback, validation_feedback

            cand_split = cand_val.get("split") if cand_has_items else None
            parent_split = parent_val.get("split") if parent_has_items else None
            is_train_gate = bool(request.full_feedback) and cand_split != "val" and parent_split != "val"

            def _sanitize_gate_side(val: Any) -> Any:
                if not (isinstance(val, Mapping) and "items" in val):
                    return val
                if is_train_gate:
                    if val.get("conditions") is None:
                        raise InvalidEvaluationResult("Train Gate requires conditions")
                    try:
                        validate_train_feedback(
                            val, parent_id=val.get("snapshot_id"), conditions=val["conditions"]
                        )
                    except (ValueError, KeyError, TypeError) as exc:
                        raise InvalidEvaluationResult(str(exc)) from exc
                    if val.get("complete") is not True:
                        raise InvalidEvaluationResult("Train Gate requires complete comparable feedback")
                    return operator_feedback(val)
                if val.get("split") != "val" or val.get("complete") is not True:
                    raise InvalidEvaluationResult("Gate requires complete validation reports")
                if "conditions" in val:
                    try:
                        return validation_feedback(val)
                    except (ValueError, KeyError, TypeError) as exc:
                        raise InvalidEvaluationResult(str(exc)) from exc
                return operator_feedback(val)

            if cand_has_items and parent_has_items:
                if is_train_gate:
                    cond_p = parent_val.get("conditions")
                    cond_c = cand_val.get("conditions")
                    if cond_p is None or cond_c is None or cond_p != cond_c:
                        raise InvalidEvaluationResult("Train Gate requires comparable conditions")
                elif "run_id" in cand_val and "run_id" in parent_val:
                    try:
                        validate_comparable(dict(cand_val), dict(parent_val))
                    except (ValueError, KeyError, TypeError) as exc:
                        raise InvalidEvaluationResult(str(exc)) from exc
                elif "conditions" in cand_val or "conditions" in parent_val:
                    if cand_val.get("conditions") != parent_val.get("conditions"):
                        raise InvalidEvaluationResult("Incomparable conditions")

            cand_sanitized = _sanitize_gate_side(cand_val)
            parent_sanitized = _sanitize_gate_side(parent_val)
            request = replace(request, candidate_val=cand_sanitized, parent_val=parent_sanitized)
            cand_val, parent_val = cand_sanitized, parent_sanitized
        paired_cfg = (getattr(kernel, "config", None) or {}).get("pairwise")
        if (
            paired_cfg is not None
            and request.pairwise_report is None
            and callable(getattr(kernel, "pairwise", None))
        ):
            cand_id = cand_val.snapshot_id if hasattr(cand_val, "snapshot_id") else cand_val.get("snapshot_id")
            parent_id = (
                parent_val.snapshot_id if hasattr(parent_val, "snapshot_id") else parent_val.get("snapshot_id")
            )
            attempt_key = key.split(":", 1)[0]
            if cand_id and parent_id:
                pair_report = kernel.pairwise(
                    attempt_key,
                    parent_id,
                    cand_id,
                    gates={"candidate_gate": cand_val, "parent_gate": parent_val},
                )
                request = replace(request, pairwise_report=pair_report)

    return _ReadCallEnrichment(
        request=request,
        extra_inputs=extra_inputs,
        experiences=experiences,
        change_history=change_history,
        history_service=history_service,
        as_stage=as_stage,
    )


def _validate_read_result(result: Any, request: Any, *, role: str) -> Any:
    """Validate structured results produced by standard 6-stage operator roles."""
    from corsi.contracts.models import DiagnosisReport, ParentSelection, Selection
    from corsi.contracts.validation import (
        validate_decision,
        validate_diagnosis,
        validate_joint_diagnosis,
        validate_rollout_plan,
        validate_selection,
    )

    if role == "select" and isinstance(request, SelectInput) and request.versions is not None:
        if isinstance(result, (Selection, ParentSelection)):
            return validate_selection(result, request.versions, count=request.parent_count)
    elif role == "rollout" and isinstance(request, RolloutInput) and isinstance(result, RolloutPlan):
        train_ids = (
            tuple(t.task_id for t in request.tasks) if request.tasks is not None else tuple(request.task_ids)
        )
        if train_ids:
            return validate_rollout_plan(
                result,
                parent_id=request.parent_id,
                train_task_ids=train_ids,
                cached_results=request.cached_results or (),
            )
    elif role == "diagnose" and isinstance(request, DiagnoseInput) and isinstance(result, DiagnosisReport):
        rollout_obj = request.rollout
        report = getattr(rollout_obj, "report", rollout_obj)
        task_ids: tuple[str, ...] = ()
        if isinstance(report, Mapping):
            task_ids = tuple(t[0] for t in (report.get("conditions") or {}).get("tasks") or ())
        parent_files = tuple(getattr(request.parent, "files", ()))
        if task_ids and parent_files:
            result = validate_diagnosis(
                result,
                parent_id=request.parent.snapshot_id,
                task_ids=task_ids,
                paths=parent_files,
            )
        if isinstance(request.extra, Mapping) and "joint_branches" in request.extra:
            validate_joint_diagnosis(result, request.extra["joint_branches"])
        return result
    elif role in ("filter", "gate") and isinstance(result, Decision):
        return validate_decision(result)
    return result


def _prepare_read_operator(
    kernel: Any,
    key: str,
    operator: Any,
    request: Any,
    *,
    role: str | None = None,
    slot: str | None = None,
    config: Mapping[str, Any] | None = None,
    config_override: Mapping[str, Any] | None = None,
    snapshot_id: str | None = None,
) -> _PreparedReadOp:
    spec_input = dict(operator) if isinstance(operator, Mapping) else None
    if spec_input is not None:
        from corsi.kernel.evaluation.managed import construct

        operator = construct(spec_input)
    eff_role = infer_role(operator, role=role, slot=slot)
    eff_slot = slot or eff_role
    timeout_s = kernel.hooks.resolve_timeout("compute", eff_slot)
    enriched = _enrich_read_call(
        kernel,
        key,
        operator,
        request,
        role=eff_role,
        slot=eff_slot,
        snapshot_id=snapshot_id,
    )
    request = enriched.request
    exec_mode = getattr(operator, "execution_mode", "subprocess" if spec_input is not None else "in_process")
    include_caps = exec_mode != "subprocess"
    use_stage_ctx = enriched.as_stage or bool(
        enriched.history_service is not None or enriched.experiences or enriched.change_history
    )
    artifact_collector: list[dict[str, str]] = []
    ctx = _build_operator_context(
        kernel,
        key,
        role=eff_role,
        slot=eff_slot,
        config=config,
        config_override=config_override,
        snapshot_id=snapshot_id,
        include_capabilities=include_caps,
        extra_inputs=enriched.extra_inputs,
        experiences=enriched.experiences,
        change_history=enriched.change_history,
        as_stage_context=use_stage_ctx,
        artifact_collector=artifact_collector,
    )
    return _PreparedReadOp(
        operator=operator,
        spec_input=spec_input,
        eff_role=eff_role,
        eff_slot=eff_slot,
        timeout_s=timeout_s,
        ctx=ctx,
        request=request,
        history_service=enriched.history_service,
        artifact_collector=artifact_collector,
        exec_mode=exec_mode,
    )


def _finish_read_operator(
    kernel: Any,
    key: str,
    operator: Any,
    result: Any,
    request: Any,
    *,
    eff_role: str,
    eff_slot: str,
    timeout_s: float,
    snapshot_id: str | None = None,
) -> tuple[Any, str, str, float]:
    result = _validate_read_result(result, request, role=eff_role)
    _commit_slot_state_if_present(kernel, eff_slot, key, result, role=eff_role)
    emitted = _extract_insights(result)
    if emitted:
        allowed = bool(getattr(operator, "writes_insights", False))
        kernel.run_state.append_insights(key, emitted, writer_allowed=allowed)
    if snapshot_id and isinstance(result, Decision) and kernel.run_state.has_record(snapshot_id):
        summary = DecisionSummary(
            slot=eff_slot,
            accepted=result.accepted,
            action=result.action or ("accept" if result.accepted else "reject"),
            reason=result.reason,
        )
        if eff_role == "filter":
            kernel.run_state.attach_filter_decision(key, snapshot_id, summary)
        elif eff_role == "gate":
            kernel.run_state.attach_gate_decision(key, snapshot_id, summary)
    return result, eff_role, eff_slot, timeout_s


def _wrap_in_process_error(fn, *args, **kwargs):
    from corsi.contracts.validation import OperatorConfigurationError
    from corsi.substrate.storage.snapshot_store import ScopeViolation

    passthrough = (
        BudgetExhausted,
        InterruptedError,
        ExecutionFailed,
        InvalidOperatorOutput,
        InvalidEvaluationResult,
        ScopeViolation,
        StatePermissionError,
        TimeoutError,
        OperatorConfigurationError,
    )
    try:
        return fn(*args, **kwargs)
    except passthrough:
        raise
    except Exception as exc:
        raise ExecutionFailed({"status": "failed", "reason": f"{type(exc).__name__}: {exc}"}) from exc


def _extract_artifact_refs(mapping: Mapping[str, Any] | None) -> dict[str, Any]:
    if not isinstance(mapping, Mapping):
        return {}
    return {k: v for k, v in mapping.items() if isinstance(v, ArtifactRef)}


def _lookup_implementation(kernel: Any, slot: str | None) -> dict[str, Any] | None:
    if not slot:
        return None
    operators = getattr(kernel, "operators", None)
    if isinstance(operators, Mapping):
        spec = operators.get(slot)
        if isinstance(spec, Mapping) and "module" in spec and "name" in spec:
            return dict(spec)
    return None


def _build_call_input_payload(
    key: str,
    role: str | None,
    request: Any,
    *,
    base_snapshot: str | None = None,
    sanitized_request: Any = None,
    ctx: Any = None,
    ctx_inputs: Mapping[str, Any] | None = None,
    raw_artifacts: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build deterministic canonical input metadata for ``call:{key}:identity``."""
    if base_snapshot is not None:
        payload: dict[str, Any] = {"parent": base_snapshot}
        if request is not None:
            payload["diagnosis"] = request
        if ctx is not None:
            payload["ctx"] = replace(_wire_context(ctx), inputs={})
        if raw_artifacts:
            payload["artifacts"] = dict(raw_artifacts)
        return payload
    if role == "select" or isinstance(request, SelectInput):
        return {
            "versions": tuple(getattr(request, "versions", ()) or ()),
            "history": tuple(getattr(request, "history", ()) or ()),
        }
    if role == "rollout" or isinstance(request, RolloutInput):
        attempt = key[: -len(":rollout")] if key.endswith(":rollout") else None
        parent_id = getattr(request, "parent_id", None)
        return {"attempt": attempt, "parent": parent_id}
    if role == "diagnose" or isinstance(request, DiagnoseInput):
        payload = {
            "parent": getattr(getattr(request, "parent", None), "snapshot_id", None),
            "report": getattr(request, "rollout", None),
        }
        if raw_artifacts:
            payload["artifacts"] = dict(raw_artifacts)
        return payload
    if role == "filter" or isinstance(request, FilterInput):
        parent = getattr(request, "parent", None)
        candidate = getattr(request, "candidate", None)
        extra = getattr(request, "extra", None)
        payload = {
            "parent": getattr(parent, "snapshot_id", None),
            "mutation": {"snapshot_id": getattr(candidate, "snapshot_id", None)},
        }
        if isinstance(extra, Mapping):
            for field in ("screened_siblings", "tool_artifacts", "declared_paths"):
                if field in extra:
                    payload[field] = extra[field]
        if isinstance(ctx_inputs, Mapping):
            for field in ("candidate_values", "reference_values", "declared_paths"):
                if field in ctx_inputs and field not in payload:
                    payload[field] = ctx_inputs[field]
        if raw_artifacts:
            payload["artifacts"] = dict(raw_artifacts)
        return payload
    if role == "gate" or isinstance(request, GateInput):
        cand_val = getattr(request, "candidate_val", None)
        parent_val = getattr(request, "parent_val", None)
        payload = {
            "parent_report": parent_val,
            "child_report": cand_val,
            "full_feedback": bool(getattr(request, "full_feedback", False)),
        }
        pairwise = getattr(request, "pairwise_report", None)
        if pairwise is not None:
            proj = sanitized_request if sanitized_request is not None else request
            payload["pairwise"] = pairwise
            payload["candidate_gate"] = getattr(proj, "candidate_val", cand_val)
            payload["parent_gate"] = getattr(proj, "parent_val", parent_val)
        return payload
    return {"artifacts": dict(raw_artifacts)} if raw_artifacts else {}


def _record_call_identity(
    kernel: Any,
    key: str,
    *,
    stage: str,
    role: str,
    request: Any,
    slot: str | None = None,
    spec_fallback: Mapping[str, Any] | None = None,
    base_snapshot: str | None = None,
    sanitized_request: Any = None,
    ctx: Any = None,
    ctx_inputs: Mapping[str, Any] | None = None,
    raw_artifacts: Mapping[str, Any] | None = None,
) -> None:
    journal = getattr(kernel, "journal", None)
    if not key or journal is None or not callable(getattr(journal, "put", None)):
        return
    id_key = f"call:{key}:identity"
    if callable(getattr(journal, "get", None)) and journal.get(id_key) is not None:
        return
    payload = _build_call_input_payload(
        key,
        role,
        request,
        base_snapshot=base_snapshot,
        sanitized_request=sanitized_request,
        ctx=ctx,
        ctx_inputs=ctx_inputs,
        raw_artifacts=raw_artifacts,
    )
    record: dict[str, Any] = {"stage": stage, "role": role, "input": encode(payload)}
    impl = _lookup_implementation(kernel, slot or stage)
    if impl is None and isinstance(spec_fallback, Mapping):
        if "module" in spec_fallback and "name" in spec_fallback:
            impl = dict(spec_fallback)
    if impl is not None:
        record["implementation"] = impl
    round_cfg = getattr(kernel, "round_configuration", None)
    if round_cfg is not None and callable(getattr(round_cfg, "call_identity", None)):
        identity = round_cfg.call_identity(slot) if slot else {}
        if not identity:
            identity = round_cfg.call_identity(role)
        if identity:
            record.update(identity)
    journal.put(id_key, record)


def _record_reused_event(kernel: Any, key: str) -> None:
    journal = getattr(kernel, "journal", None)
    archive = getattr(kernel, "archive", None)
    if not key or journal is None or archive is None:
        return
    if not callable(getattr(journal, "event", None)) or archive.get(f"reused:{key}") is not None:
        return
    source = archive.get(f"runtime:call:{key}:terminal") or archive.get(f"{key}:call-result")
    if source is None:
        return
    attempt_id = _resolve_call_attempt_id(archive, key)
    if attempt_id is None:
        return
    artifacts = list((source.get("event") or {}).get("artifacts") or ())
    journal.event(
        f"reused:{key}",
        "recovery_recorded",
        action="reused",
        call_id=key,
        attempt_id=attempt_id,
        artifacts=artifacts,
    )


def _subprocess_read_params(
    operator: Any,
    spec_input: dict[str, Any] | None,
    kernel: Any,
    eff_slot: str,
) -> tuple[dict[str, Any], str]:
    from corsi.contracts.interfaces import resolve_operator_method

    spec = spec_input if spec_input is not None else _derive_operator_spec(operator, kernel, eff_slot)
    if spec is None:
        raise TypeError(
            f"Subprocess operator {type(operator).__name__} must be importable with serializable config"
        )
    method = "run" if resolve_operator_method(operator, "run") is not None else "__call__"
    return spec, method


def _prepare_and_record_read(
    kernel: Any,
    key: str,
    operator: Any,
    *,
    request: Any,
    role: str | None = None,
    slot: str | None = None,
    config: Mapping[str, Any] | None = None,
    config_override: Mapping[str, Any] | None = None,
    snapshot_id: str | None = None,
) -> _PreparedReadOp:
    original_request = request
    raw_artifacts = _extract_artifact_refs(getattr(original_request, "extra", None))
    prepared = _prepare_read_operator(
        kernel,
        key,
        operator,
        request,
        role=role,
        slot=slot,
        config=config,
        config_override=config_override,
        snapshot_id=snapshot_id,
    )
    kernel.active_stage = prepared.eff_role or prepared.eff_slot
    id_request = original_request
    pairwise_val = getattr(prepared.request, "pairwise_report", None)
    if pairwise_val is not None and is_dataclass(original_request) and hasattr(original_request, "pairwise_report"):
        id_request = replace(original_request, pairwise_report=pairwise_val)
    _record_call_identity(
        kernel,
        key,
        stage=prepared.eff_role or prepared.eff_slot,
        role=prepared.eff_role,
        request=id_request,
        slot=prepared.eff_slot,
        spec_fallback=prepared.spec_input,
        sanitized_request=prepared.request,
        ctx_inputs=getattr(prepared.ctx, "inputs", None),
        raw_artifacts=raw_artifacts,
    )
    return prepared


def _execute_read_operator(
    kernel: Any,
    key: str,
    operator: Any,
    *,
    request: Any,
    role: str | None = None,
    slot: str | None = None,
    config: Mapping[str, Any] | None = None,
    config_override: Mapping[str, Any] | None = None,
    snapshot_id: str | None = None,
) -> tuple[Any, str, str, float]:
    prep = _prepare_and_record_read(
        kernel,
        key,
        operator,
        request=request,
        role=role,
        slot=slot,
        config=config,
        config_override=config_override,
        snapshot_id=snapshot_id,
    )
    if prep.exec_mode == "subprocess":
        spec, method = _subprocess_read_params(prep.operator, prep.spec_input, kernel, prep.eff_slot)
        result = execute_read_subprocess(
            kernel,
            key,
            spec,
            method=method,
            request=prep.request,
            ctx=prep.ctx,
            role=prep.eff_role,
            slot=prep.eff_slot,
            timeout_s=prep.timeout_s,
            snapshot_id=snapshot_id,
            history_service=prep.history_service,
        )
    else:
        if prep.spec_input is not None:
            result = _wrap_in_process_error(_invoke_read_operator, prep.operator, prep.request, prep.ctx)
        else:
            result = _invoke_read_operator(prep.operator, prep.request, prep.ctx)
        flush_in_process_artifacts(kernel, key, prep.artifact_collector)
    return _finish_read_operator(
        kernel,
        key,
        prep.operator,
        result,
        prep.request,
        eff_role=prep.eff_role,
        eff_slot=prep.eff_slot,
        timeout_s=prep.timeout_s,
        snapshot_id=snapshot_id,
    )


def _execute_read_operator_steps(
    kernel: Any,
    key: str,
    operator: Any,
    *,
    request: Any,
    role: str | None = None,
    slot: str | None = None,
    config: Mapping[str, Any] | None = None,
    config_override: Mapping[str, Any] | None = None,
    snapshot_id: str | None = None,
):
    prep = _prepare_and_record_read(
        kernel,
        key,
        operator,
        request=request,
        role=role,
        slot=slot,
        config=config,
        config_override=config_override,
        snapshot_id=snapshot_id,
    )
    if prep.exec_mode == "subprocess":
        spec, method = _subprocess_read_params(prep.operator, prep.spec_input, kernel, prep.eff_slot)
        result = yield from execute_read_subprocess_steps(
            kernel,
            key,
            spec,
            method=method,
            request=prep.request,
            ctx=prep.ctx,
            role=prep.eff_role,
            slot=prep.eff_slot,
            timeout_s=prep.timeout_s,
            snapshot_id=snapshot_id,
            history_service=prep.history_service,
        )
    else:
        if prep.spec_input is not None:
            result = _wrap_in_process_error(_invoke_read_operator, prep.operator, prep.request, prep.ctx)
        else:
            result = _invoke_read_operator(prep.operator, prep.request, prep.ctx)
        flush_in_process_artifacts(kernel, key, prep.artifact_collector)
    return _finish_read_operator(
        kernel,
        key,
        prep.operator,
        result,
        prep.request,
        eff_role=prep.eff_role,
        eff_slot=prep.eff_slot,
        timeout_s=prep.timeout_s,
        snapshot_id=snapshot_id,
    )


def _finalize_compute(
    kernel: Any,
    key: str,
    cache_key: str,
    result: Any,
    *,
    eff_slot: str,
    timeout_s: float,
    started: float,
    label: str | None,
    eff_role: str | None = None,
) -> Any:
    _checkpoint(kernel, f"{eff_role or eff_slot}:result")
    _store_cached(kernel, cache_key, result)
    _checkpoint(kernel, f"{eff_role or eff_slot}:saved")
    _checkpoint(kernel, "call:completed")
    _save_call_terminal(
        kernel,
        key,
        "completed",
        value=encode(result),
        stage=eff_role or eff_slot,
        op_kind="compute",
    )
    _checkpoint(kernel, f"{eff_role or eff_slot}:committed")
    _checkpoint(kernel, "call:committed")
    _checkpoint(kernel, "compute:committed")
    duration_ms = (time.perf_counter() - started) * 1000.0
    extra = {**kernel.hooks.attribution("compute", eff_slot), "timeout_s": timeout_s}
    if label:
        extra["label"] = label
    kernel.hooks.emit_event(
        kernel.events,
        op_kind="compute",
        slot=eff_slot,
        key=key,
        status="ok",
        duration_ms=duration_ms,
        extra=extra,
    )
    return result


def run_compute(
    kernel: Any,
    key: str,
    operator: Any,
    *,
    request: Any,
    target_snapshot_id: str | None = None,
    slot: str | None = None,
    role: str | None = None,
    label: str | None = None,
    config_override: Mapping[str, Any] | None = None,
) -> Any:
    from corsi.substrate.storage.snapshot_store import ScopeViolation

    cache_key = _validate_call_key(key)
    is_filter_seq = isinstance(operator, Sequence) and not isinstance(operator, (str, bytes))
    eff_stage = "filter" if is_filter_seq else (role or slot)
    _replay_terminal_failure(kernel, key)
    hit, cached = _load_cached(kernel, cache_key)
    if hit:
        _save_call_terminal(kernel, key, "completed", value=encode(cached), stage=eff_stage, op_kind="compute")
        _record_reused_event(kernel, key)
        return cached
    _check_not_cancelled(kernel)
    started = time.perf_counter()
    try:
        if is_filter_seq:
            result = _run_filter_sequence(
                kernel,
                key,
                operator,
                request=request,
                target_snapshot_id=target_snapshot_id,
                slot=slot,
                config_override=config_override,
            )
            eff_role = "filter"
            eff_slot = slot or "filter"
            timeout_s = kernel.hooks.resolve_timeout("compute", eff_slot)
        else:
            result, eff_role, eff_slot, timeout_s = _execute_read_operator(
                kernel,
                key,
                operator,
                request=request,
                role=role,
                slot=slot,
                config_override=config_override,
                snapshot_id=target_snapshot_id,
            )
    except (*_DETERMINISTIC_CALL_ERRORS, ScopeViolation) as exc:
        _record_failure_terminal(kernel, key, exc, stage=eff_stage, op_kind="compute")
        raise
    return _finalize_compute(
        kernel,
        key,
        cache_key,
        result,
        eff_slot=eff_slot,
        timeout_s=timeout_s,
        started=started,
        label=label,
        eff_role=eff_role,
    )


def run_compute_steps(
    kernel: Any,
    key: str,
    operator: Any,
    *,
    request: Any,
    target_snapshot_id: str | None = None,
    slot: str | None = None,
    role: str | None = None,
    label: str | None = None,
    config_override: Mapping[str, Any] | None = None,
):
    from corsi.substrate.storage.snapshot_store import ScopeViolation

    cache_key = _validate_call_key(key)
    is_filter_seq = isinstance(operator, Sequence) and not isinstance(operator, (str, bytes))
    eff_stage = "filter" if is_filter_seq else (role or slot)
    _replay_terminal_failure(kernel, key)
    hit, cached = _load_cached(kernel, cache_key)
    if hit:
        _save_call_terminal(kernel, key, "completed", value=encode(cached), stage=eff_stage, op_kind="compute")
        _record_reused_event(kernel, key)
        return cached
    _check_not_cancelled(kernel)
    started = time.perf_counter()
    try:
        if is_filter_seq:
            result = yield from _run_filter_sequence_steps(
                kernel,
                key,
                operator,
                request=request,
                target_snapshot_id=target_snapshot_id,
                slot=slot,
                config_override=config_override,
            )
            eff_role = "filter"
            eff_slot = slot or "filter"
            timeout_s = kernel.hooks.resolve_timeout("compute", eff_slot)
        else:
            result, eff_role, eff_slot, timeout_s = yield from _execute_read_operator_steps(
                kernel,
                key,
                operator,
                request=request,
                role=role,
                slot=slot,
                config_override=config_override,
                snapshot_id=target_snapshot_id,
            )
    except (*_DETERMINISTIC_CALL_ERRORS, ScopeViolation) as exc:
        _record_failure_terminal(kernel, key, exc, stage=eff_stage, op_kind="compute")
        raise
    return _finalize_compute(
        kernel,
        key,
        cache_key,
        result,
        eff_slot=eff_slot,
        timeout_s=timeout_s,
        started=started,
        label=label,
        eff_role=eff_role,
    )


def _prepare_filter_item(
    spec_list: Sequence[Any],
    idx: int,
    flt: Any,
) -> tuple[Any, Any, str, Mapping[str, Any] | None]:
    item_cfg: Mapping[str, Any] | None = None
    if idx < len(spec_list) and isinstance(spec_list[idx], Mapping):
        raw_cfg = spec_list[idx].get("config")
        if isinstance(raw_cfg, Mapping):
            item_cfg = raw_cfg
    flt_input: Any = flt
    if isinstance(flt, Mapping):
        from corsi.kernel.evaluation.managed import construct

        if item_cfg is None and isinstance(flt.get("config"), Mapping):
            item_cfg = flt.get("config")
        flt = construct(dict(flt))
    elif idx < len(spec_list) and isinstance(spec_list[idx], Mapping):
        spec_item = spec_list[idx]
        cls = type(flt)
        matches_cls = spec_item.get("module") == cls.__module__ and spec_item.get("name") == cls.__qualname__
        if matches_cls and getattr(cls, "execution_mode", "in_process") == "subprocess":
            flt_input = dict(spec_item)
    flt_slot = getattr(flt, "slot", None) or f"filter_{idx}:{type(flt).__name__}"
    return flt, flt_input, flt_slot, item_cfg


def _run_filter_sequence(
    kernel: Any,
    key: str,
    filters: Sequence[Any],
    *,
    request: Any,
    target_snapshot_id: str | None = None,
    slot: str | None = None,
    config_override: Mapping[str, Any] | None = None,
) -> Decision:
    if not filters:
        return Decision(True, "No filter operators configured")
    _record_call_identity(
        kernel,
        key,
        stage="filter",
        role="filter",
        request=request,
        slot=slot or "filter",
        raw_artifacts=_extract_artifact_refs(getattr(request, "extra", None)),
    )
    raw_filter_specs = (getattr(kernel, "operators", None) or {}).get(slot or "filter")
    spec_list = raw_filter_specs if isinstance(raw_filter_specs, list) else []
    last_decision = Decision(True, "Passed all filters")
    for idx, raw_flt in enumerate(filters):
        step_key = f"{key}:{idx}"
        step_cache = _validate_call_key(step_key)
        hit, cached = _load_cached(kernel, step_cache)
        if hit:
            if not isinstance(cached, Decision):
                raise TypeError(f"Cached filter output for {step_key} must be Decision")
            last_decision = cached
            if not cached.accepted or cached.action == "abort_proposal":
                return cached
            continue
        _check_not_cancelled(kernel)
        flt, flt_input, flt_slot, item_cfg = _prepare_filter_item(spec_list, idx, raw_flt)
        decision, _eff_role, _eff_slot, _timeout_s = _execute_read_operator(
            kernel,
            step_key,
            flt_input,
            request=request,
            role="filter",
            slot=flt_slot,
            config=item_cfg,
            config_override=config_override,
            snapshot_id=target_snapshot_id,
        )
        if not isinstance(decision, Decision):
            raise TypeError(f"Filter operator {type(flt).__name__} must return Decision")
        _store_cached(kernel, step_cache, decision)
        last_decision = decision
        if not decision.accepted or decision.action == "abort_proposal":
            return decision
    return last_decision


def _run_filter_sequence_steps(
    kernel: Any,
    key: str,
    filters: Sequence[Any],
    *,
    request: Any,
    target_snapshot_id: str | None = None,
    slot: str | None = None,
    config_override: Mapping[str, Any] | None = None,
):
    if not filters:
        return Decision(True, "No filter operators configured")
    _record_call_identity(
        kernel,
        key,
        stage="filter",
        role="filter",
        request=request,
        slot=slot or "filter",
        raw_artifacts=_extract_artifact_refs(getattr(request, "extra", None)),
    )
    raw_filter_specs = (getattr(kernel, "operators", None) or {}).get(slot or "filter")
    spec_list = raw_filter_specs if isinstance(raw_filter_specs, list) else []
    last_decision = Decision(True, "Passed all filters")
    for idx, raw_flt in enumerate(filters):
        step_key = f"{key}:{idx}"
        step_cache = _validate_call_key(step_key)
        hit, cached = _load_cached(kernel, step_cache)
        if hit:
            if not isinstance(cached, Decision):
                raise TypeError(f"Cached filter output for {step_key} must be Decision")
            last_decision = cached
            if not cached.accepted or cached.action == "abort_proposal":
                return cached
            continue
        _check_not_cancelled(kernel)
        flt, flt_input, flt_slot, item_cfg = _prepare_filter_item(spec_list, idx, raw_flt)
        decision, _eff_role, _eff_slot, _timeout_s = yield from _execute_read_operator_steps(
            kernel,
            step_key,
            flt_input,
            request=request,
            role="filter",
            slot=flt_slot,
            config=item_cfg,
            config_override=config_override,
            snapshot_id=target_snapshot_id,
        )
        if not isinstance(decision, Decision):
            raise TypeError(f"Filter operator {type(flt).__name__} must return Decision")
        _store_cached(kernel, step_cache, decision)
        last_decision = decision
        if not decision.accepted or decision.action == "abort_proposal":
            return decision
    return last_decision


def _scope_spec_to_rule_dict(spec: ScopeSpec) -> dict[str, Any]:
    return {
        "editable": list(spec.editable_globs),
        "readonly": list(spec.readonly_globs),
        "no_access": list(spec.no_access_globs),
        "allow_executable_agent_config": list(spec.allow_executable_agent_config),
    }


def _validate_scope_override(run_scope: ScopeGuard, override: ScopeSpec, base_snapshot: Snapshot) -> ScopeGuard:
    validate_subscope_containment(
        _scope_spec_to_rule_dict(override),
        _scope_spec_to_rule_dict(run_scope.spec),
    )
    for pattern in override.readonly_globs:
        for probe in _pattern_probes(pattern):
            resolved = run_scope.resolve(probe)
            if resolved in (FileAccess.NO_ACCESS, FileAccess.HIDDEN):
                raise ValueError(
                    f"scope_override cannot expose forbidden path via readonly glob {pattern!r} "
                    f"(resolves to {resolved.value!r} on {probe!r})"
                )
    merged_spec = ScopeSpec(
        editable_globs=override.editable_globs,
        readonly_globs=override.readonly_globs,
        no_access_globs=tuple(sorted(set(override.no_access_globs) | set(run_scope.spec.no_access_globs))),
        allow_executable_agent_config=override.allow_executable_agent_config,
    )
    override_guard = ScopeGuard(merged_spec, guardrail_globs=run_scope.guardrail_globs)
    for path in base_snapshot.files:
        root_access = run_scope.resolve(path)
        override_access = override_guard.resolve(path)
        if override_access == FileAccess.EDITABLE and root_access != FileAccess.EDITABLE:
            raise ValueError(f"scope_override cannot widen editable access for {path!r}")
        if override_access != FileAccess.NO_ACCESS and root_access in (FileAccess.NO_ACCESS, FileAccess.HIDDEN):
            raise ValueError(f"scope_override cannot expose forbidden path {path!r}")
    return override_guard


@dataclass(frozen=True)
class _PreparedEditCall:
    editor: Any
    spec_input: dict[str, Any] | None
    parent_snap: Snapshot
    effective_scope: ScopeGuard
    ctx: Any
    policy: Mapping[str, Any]
    validator: Any
    validate_fn: Any
    timeout_s: float
    history_service: Any
    artifact_collector: list[dict[str, str]]


def _prepare_edit(
    kernel: Any,
    key: str,
    base_snapshot: str,
    editor: Any,
    *,
    request: Any,
    scope_override: ScopeSpec | None,
    slot: str,
    config_override: Mapping[str, Any] | None,
    extra_inputs: Mapping[str, Any] | None = None,
) -> _PreparedEditCall:
    spec_input = dict(editor) if isinstance(editor, Mapping) else None
    if spec_input is not None:
        from corsi.kernel.evaluation.managed import construct

        editor = construct(spec_input)
    timeout_s = kernel.hooks.resolve_timeout("edit", slot)
    parent_snap = kernel.snapshots.load(base_snapshot)
    effective_scope = (
        _validate_scope_override(kernel.scope, scope_override, parent_snap)
        if scope_override is not None
        else kernel.scope
    )
    op_cls = editor if isinstance(editor, type) else type(editor)
    limited = bool(getattr(op_cls, "train_only_context", False))
    raw_extra: dict[str, Any] = {}
    req_extra = getattr(request, "extra", None)
    if isinstance(req_extra, Mapping):
        raw_extra.update(req_extra)
    if isinstance(extra_inputs, Mapping):
        raw_extra.update(extra_inputs)
    resolved_extra_inputs = resolve_artifact_refs(kernel, key, raw_extra) if raw_extra else {}
    if isinstance(req_extra, Mapping) and is_dataclass(request) and hasattr(request, "extra"):
        resolved_req_extra = {k: resolved_extra_inputs.get(k, v) for k, v in req_extra.items()}
        if resolved_req_extra != dict(req_extra):
            request = replace(request, extra=resolved_req_extra)
    experiences: tuple[dict, ...] = ()
    history_rows: tuple[Any, ...] = ()
    if not limited and callable(getattr(kernel, "experiences", None)):
        experiences = tuple(kernel.experiences())
    if not limited and isinstance(resolved_extra_inputs.get("history"), Sequence) and not isinstance(
        resolved_extra_inputs.get("history"), (str, bytes)
    ):
        history_rows = tuple(resolved_extra_inputs["history"])
    history_service = build_history_service(
        kernel,
        key,
        role="optimize",
        slot=slot,
        operator=editor,
        parent_id=parent_snap.snapshot_id,
        effective_scope=effective_scope,
        experiences=experiences,
    )
    include_caps = getattr(editor, "execution_mode", "subprocess") != "subprocess"
    use_stage_ctx = isinstance(editor, OptimizeOperator) or bool(
        history_service is not None or experiences or history_rows
    )
    artifact_collector: list[dict[str, str]] = []
    ctx = _build_operator_context(
        kernel,
        key,
        role="optimize",
        slot=slot,
        config_override=config_override,
        snapshot_id=base_snapshot,
        include_capabilities=include_caps,
        extra_inputs=resolved_extra_inputs,
        experiences=experiences,
        history=history_rows,
        scope_spec=effective_scope.spec,
        as_stage_context=use_stage_ctx,
        artifact_collector=artifact_collector,
    )
    op_spec = (getattr(kernel, "operators", None) or {}).get(slot)
    workspace_policy = op_spec.get("workspace") if isinstance(op_spec, Mapping) else None
    policy = workspace_policy if isinstance(workspace_policy, Mapping) else {}
    validator = None
    if policy.get("resource_validator"):
        from corsi.harness.registry import resource_validator

        validator = resource_validator(policy["resource_validator"])
    has_res_validator = getattr(kernel, "validate_candidate", None) is not None and callable(
        getattr(kernel, "validate_candidate_resources", None)
    )
    if scope_override is not None or has_res_validator:
        def _validate_all(files):
            if scope_override is not None and getattr(kernel, "scope", None) is not None:
                from corsi.substrate.storage.snapshot_store import ScopeViolation, actual_diff

                before_vis = {
                    p: parent_snap.files[p] for p in kernel.scope.visible_paths(parent_snap.files, warn=False)
                }
                after_vis = {p: files[p] for p in kernel.scope.visible_paths(files, warn=False)}
                root_violations = kernel.scope.violations(actual_diff(before_vis, after_vis))
                if root_violations:
                    raise ScopeViolation(
                        tuple(v.path for v in root_violations),
                        violations=root_violations,
                        unmanaged_paths=(),
                    )
            if has_res_validator:
                kernel.validate_candidate_resources(files)

        validate_fn: Any = _validate_all
    else:
        validate_fn = None
    return _PreparedEditCall(
        editor=editor,
        spec_input=spec_input,
        parent_snap=parent_snap,
        effective_scope=effective_scope,
        ctx=ctx,
        policy=policy,
        validator=validator,
        validate_fn=validate_fn,
        timeout_s=timeout_s,
        history_service=history_service,
        artifact_collector=artifact_collector,
    )


def _edit_in_process(
    kernel: Any,
    editor: Any,
    parent_snap: Snapshot,
    effective_scope: ScopeGuard,
    policy: Mapping[str, Any],
    validator: Any,
    validate_fn: Any,
    request: Any,
    ctx: Any,
) -> tuple[Any, Any]:
    with tempfile.TemporaryDirectory(prefix="corsi-edit-") as tmp_dir:
        tmp_path = Path(tmp_dir) / "workspace"
        tmp_path.mkdir(parents=True, exist_ok=True)
        visible = kernel.snapshots.view(parent_snap, effective_scope)
        for rel_path, content in visible.files.items():
            dest = tmp_path / rel_path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(content)
        workspace = CandidateDirectory(
            tmp_path,
            parent_snap.snapshot_id,
            effective_scope,
            max_operations=policy.get("max_operations"),
            resource_validator=validator,
        )
        receipt = _invoke_edit_operator(editor, workspace, request, ctx)
        if receipt is None:
            receipt = EditReceipt(summary="")
        cand_result = kernel.snapshots.create_candidate(parent_snap, workspace, validate=validate_fn)
    return cand_result, receipt


def _finalize_edit(
    kernel: Any,
    key: str,
    cache_key: str,
    parent_snap: Snapshot,
    cand_result: Any,
    receipt: Any,
    *,
    base_snapshot: str,
    origin_parent_id: str | None,
    request: Any,
    slot: str,
    timeout_s: float,
    started: float,
    label: str | None,
) -> tuple[Snapshot, Any]:
    if cand_result.snapshot is None:
        _commit_slot_state_if_present(kernel, slot, key, receipt, role="optimize")
        receipt = EditReceipt(
            summary="No actual diff",
            changed_paths=(),
            tool_artifacts=tuple(getattr(receipt, "tool_artifacts", ()) or ()),
        )
        _checkpoint(kernel, f"{slot}:result")
        _store_cached(kernel, cache_key, (parent_snap.snapshot_id, receipt))
        _checkpoint(kernel, f"{slot}:saved")
        _checkpoint(kernel, "call:completed")
        _save_call_terminal(
            kernel,
            key,
            "completed",
            value=encode({"snapshot_id": parent_snap.snapshot_id}),
            stage=slot,
            op_kind="edit",
        )
        _checkpoint(kernel, f"{slot}:committed")
        _checkpoint(kernel, "call:committed")
        _checkpoint(kernel, "edit:committed")
        duration_ms = (time.perf_counter() - started) * 1000.0
        extra = {**kernel.hooks.attribution("edit", slot), "timeout_s": timeout_s, "no_op": True}
        if label:
            extra["label"] = label
        kernel.hooks.emit_event(
            kernel.events,
            op_kind="edit",
            slot=slot,
            key=key,
            status="ok",
            duration_ms=duration_ms,
            extra=extra,
        )
        return parent_snap, receipt
    if getattr(kernel, "scope", None) is not None:
        from corsi.substrate.storage.snapshot_store import ScopeViolation

        violations = kernel.scope.violations(cand_result.diff)
        if violations:
            raise ScopeViolation(tuple(v.path for v in violations), violations=violations)
    new_snap = kernel.snapshots.save(cand_result.snapshot)
    _commit_slot_state_if_present(kernel, slot, key, receipt, role="optimize")
    bind_snapshot = getattr(kernel, "_bind_candidate_model_snapshot", None)
    if getattr(kernel, "trainer", None) is not None and callable(bind_snapshot):
        bind_snapshot(key, new_snap)
    diff = kernel.run_state.diff(new_snap.snapshot_id, against=origin_parent_id or base_snapshot)
    kernel.run_state.record_scratch(
        key,
        new_snap.snapshot_id,
        base_snapshot_id=base_snapshot,
        origin_parent_id=origin_parent_id or base_snapshot,
        step_key=key,
        focus_paths=tuple(getattr(request, "focus_paths", ()) or ()),
        intent=str(getattr(request, "instruction", "") or ""),
        diff_fingerprint=diff.fingerprint,
        diff_stat=diff.stat,
    )
    _checkpoint(kernel, f"{slot}:result")
    if slot.endswith(".optimize"):
        _checkpoint(kernel, "optimize:result")
    _store_cached(kernel, cache_key, (new_snap.snapshot_id, receipt))
    _checkpoint(kernel, f"{slot}:saved")
    _checkpoint(kernel, "call:completed")
    _save_call_terminal(
        kernel,
        key,
        "completed",
        value=encode({"snapshot_id": new_snap.snapshot_id}),
        stage=slot,
        op_kind="edit",
        snapshot_id=new_snap.snapshot_id,
    )
    _checkpoint(kernel, f"{slot}:committed")
    _checkpoint(kernel, "call:committed")
    _checkpoint(kernel, "edit:committed")
    duration_ms = (time.perf_counter() - started) * 1000.0
    extra = {**kernel.hooks.attribution("edit", slot), "timeout_s": timeout_s}
    if label:
        extra["label"] = label
    kernel.hooks.emit_event(
        kernel.events,
        op_kind="edit",
        slot=slot,
        key=key,
        status="ok",
        duration_ms=duration_ms,
        extra=extra,
    )
    return new_snap, receipt


def run_edit(
    kernel: Any,
    key: str,
    base_snapshot: str,
    editor: Any,
    *,
    request: Any,
    origin_parent_id: str | None = None,
    scope_override: ScopeSpec | None = None,
    slot: str = "optimize",
    label: str | None = None,
    config_override: Mapping[str, Any] | None = None,
    extra_inputs: Mapping[str, Any] | None = None,
) -> tuple[Snapshot, Any]:
    from corsi.substrate.storage.snapshot_store import ScopeViolation

    cache_key = _validate_call_key(key)
    _replay_terminal_failure(kernel, key)
    hit, cached = _load_cached(kernel, cache_key)
    if hit:
        snap_id, receipt = cached
        _save_call_terminal(
            kernel,
            key,
            "completed",
            value=encode({"snapshot_id": snap_id}),
            stage=slot,
            op_kind="edit",
            snapshot_id=snap_id if snap_id != base_snapshot else None,
        )
        _record_reused_event(kernel, key)
        return kernel.snapshots.load(snap_id), receipt
    _check_not_cancelled(kernel)
    started = time.perf_counter()
    raw_edit_extra: dict[str, Any] = {}
    if isinstance(getattr(request, "extra", None), Mapping):
        raw_edit_extra.update(request.extra)
    if isinstance(extra_inputs, Mapping):
        raw_edit_extra.update(extra_inputs)
    raw_artifacts = _extract_artifact_refs(raw_edit_extra)
    cleanup_callbacks: list[Any] = []
    try:
        prep = _prepare_edit(
            kernel,
            key,
            base_snapshot,
            editor,
            request=request,
            scope_override=scope_override,
            slot=slot,
            config_override=config_override,
            extra_inputs=extra_inputs,
        )
        editor = prep.editor
        spec_input = prep.spec_input
        parent_snap = prep.parent_snap
        effective_scope = prep.effective_scope
        ctx = prep.ctx
        policy = prep.policy
        validator = prep.validator
        validate_fn = prep.validate_fn
        timeout_s = prep.timeout_s
        history_service = prep.history_service
        artifact_collector = prep.artifact_collector
        kernel.active_stage = slot.rsplit(".", 1)[-1]
        _record_call_identity(
            kernel,
            key,
            stage=slot,
            role="edit",
            request=request,
            slot=slot,
            spec_fallback=spec_input,
            base_snapshot=base_snapshot,
            ctx=ctx,
            raw_artifacts=raw_artifacts,
        )
        if getattr(editor, "execution_mode", "subprocess") == "subprocess":
            spec = spec_input if spec_input is not None else _derive_operator_spec(editor, kernel, slot)
            if spec is None:
                raise TypeError(
                    f"Subprocess editor {type(editor).__name__} must be importable with serializable config"
                )
            cand_result, receipt = execute_edit_subprocess(
                kernel,
                key,
                spec,
                parent_snap=parent_snap,
                effective_scope=effective_scope,
                workspace_policy=policy,
                request=request,
                ctx=ctx,
                slot=slot,
                timeout_s=timeout_s,
                validate_fn=validate_fn,
                history_service=history_service,
                cleanup_out=cleanup_callbacks,
            )
        else:
            if spec_input is not None:
                cand_result, receipt = _wrap_in_process_error(
                    _edit_in_process,
                    kernel,
                    editor,
                    parent_snap,
                    effective_scope,
                    policy,
                    validator,
                    validate_fn,
                    request,
                    ctx,
                )
            else:
                cand_result, receipt = _edit_in_process(
                    kernel,
                    editor,
                    parent_snap,
                    effective_scope,
                    policy,
                    validator,
                    validate_fn,
                    request,
                    ctx,
                )
            flush_in_process_artifacts(kernel, key, artifact_collector)
        finalized = _finalize_edit(
            kernel,
            key,
            cache_key,
            parent_snap,
            cand_result,
            receipt,
            base_snapshot=base_snapshot,
            origin_parent_id=origin_parent_id,
            request=request,
            slot=slot,
            timeout_s=timeout_s,
            started=started,
            label=label,
        )
        for cleanup_fn in cleanup_callbacks:
            cleanup_fn()
        return finalized
    except (*_DETERMINISTIC_CALL_ERRORS, ScopeViolation) as exc:
        _record_failure_terminal(kernel, key, exc, stage=slot, op_kind="edit")
        for cleanup_fn in cleanup_callbacks:
            cleanup_fn()
        raise


def run_edit_steps(
    kernel: Any,
    key: str,
    base_snapshot: str,
    editor: Any,
    *,
    request: Any,
    origin_parent_id: str | None = None,
    scope_override: ScopeSpec | None = None,
    slot: str = "optimize",
    label: str | None = None,
    config_override: Mapping[str, Any] | None = None,
    extra_inputs: Mapping[str, Any] | None = None,
):
    from corsi.substrate.storage.snapshot_store import ScopeViolation

    cache_key = _validate_call_key(key)
    _replay_terminal_failure(kernel, key)
    hit, cached = _load_cached(kernel, cache_key)
    if hit:
        snap_id, receipt = cached
        _save_call_terminal(
            kernel,
            key,
            "completed",
            value=encode({"snapshot_id": snap_id}),
            stage=slot,
            op_kind="edit",
            snapshot_id=snap_id if snap_id != base_snapshot else None,
        )
        _record_reused_event(kernel, key)
        return kernel.snapshots.load(snap_id), receipt
    _check_not_cancelled(kernel)
    started = time.perf_counter()
    raw_edit_extra: dict[str, Any] = {}
    if isinstance(getattr(request, "extra", None), Mapping):
        raw_edit_extra.update(request.extra)
    if isinstance(extra_inputs, Mapping):
        raw_edit_extra.update(extra_inputs)
    raw_artifacts = _extract_artifact_refs(raw_edit_extra)
    cleanup_callbacks: list[Any] = []
    try:
        prep = _prepare_edit(
            kernel,
            key,
            base_snapshot,
            editor,
            request=request,
            scope_override=scope_override,
            slot=slot,
            config_override=config_override,
            extra_inputs=extra_inputs,
        )
        editor = prep.editor
        spec_input = prep.spec_input
        parent_snap = prep.parent_snap
        effective_scope = prep.effective_scope
        ctx = prep.ctx
        policy = prep.policy
        validator = prep.validator
        validate_fn = prep.validate_fn
        timeout_s = prep.timeout_s
        history_service = prep.history_service
        artifact_collector = prep.artifact_collector
        kernel.active_stage = slot.rsplit(".", 1)[-1]
        _record_call_identity(
            kernel,
            key,
            stage=slot,
            role="edit",
            request=request,
            slot=slot,
            spec_fallback=spec_input,
            base_snapshot=base_snapshot,
            ctx=ctx,
            raw_artifacts=raw_artifacts,
        )
        if getattr(editor, "execution_mode", "subprocess") == "subprocess":
            spec = spec_input if spec_input is not None else _derive_operator_spec(editor, kernel, slot)
            if spec is None:
                raise TypeError(
                    f"Subprocess editor {type(editor).__name__} must be importable with serializable config"
                )
            cand_result, receipt = yield from execute_edit_subprocess_steps(
                kernel,
                key,
                spec,
                parent_snap=parent_snap,
                effective_scope=effective_scope,
                workspace_policy=policy,
                request=request,
                ctx=ctx,
                slot=slot,
                timeout_s=timeout_s,
                validate_fn=validate_fn,
                history_service=history_service,
                cleanup_out=cleanup_callbacks,
            )
        else:
            if spec_input is not None:
                cand_result, receipt = _wrap_in_process_error(
                    _edit_in_process,
                    kernel,
                    editor,
                    parent_snap,
                    effective_scope,
                    policy,
                    validator,
                    validate_fn,
                    request,
                    ctx,
                )
            else:
                cand_result, receipt = _edit_in_process(
                    kernel,
                    editor,
                    parent_snap,
                    effective_scope,
                    policy,
                    validator,
                    validate_fn,
                    request,
                    ctx,
                )
            flush_in_process_artifacts(kernel, key, artifact_collector)
        finalized = _finalize_edit(
            kernel,
            key,
            cache_key,
            parent_snap,
            cand_result,
            receipt,
            base_snapshot=base_snapshot,
            origin_parent_id=origin_parent_id,
            request=request,
            slot=slot,
            timeout_s=timeout_s,
            started=started,
            label=label,
        )
        for cleanup_fn in cleanup_callbacks:
            cleanup_fn()
        return finalized
    except (*_DETERMINISTIC_CALL_ERRORS, ScopeViolation) as exc:
        _record_failure_terminal(kernel, key, exc, stage=slot, op_kind="edit")
        for cleanup_fn in cleanup_callbacks:
            cleanup_fn()
        raise


def _check_train_task_ids(kernel: Any, task_ids: Sequence[str] | None) -> tuple[str, ...] | None:
    if not task_ids:
        return None
    non_train = {
        task.task_id
        for task in getattr(kernel, "tasks", ())
        if getattr(task, "split", "train") in ("val", "test")
    }
    forbidden = [tid for tid in task_ids if tid in non_train]
    if forbidden:
        raise StatePermissionError(f"rt.rollout forbids val/test task_ids: {forbidden}")
    return tuple(task_ids)


def _check_task_pool_decontamination(kernel: Any, task_pool: TaskPoolRef | None) -> None:
    if task_pool is None:
        return
    sealed_tasks = [
        task for task in getattr(kernel, "tasks", ()) if getattr(task, "split", "") in ("val", "test")
    ]
    guard = DecontaminationGuard.from_tasks(sealed_tasks)
    for row in task_pool.tasks:
        if guard.is_contaminated(dict(row)):
            raise StatePermissionError(
                f"Task pool {task_pool.pool_id!r} failed decontamination check against val/test"
            )


def _evaluate_supports_kwargs(evaluate_fn: Any) -> bool:
    try:
        params = inspect.signature(evaluate_fn).parameters.values()
        return any(param.kind == inspect.Parameter.VAR_KEYWORD for param in params)
    except (TypeError, ValueError):
        return False


def run_rollout(
    kernel: Any,
    key: str,
    snapshot_id: str | Sequence[str],
    *,
    plan: RolloutPlan | None = None,
    task_ids: Sequence[str] | None = None,
    task_pool: TaskPoolRef | None = None,
    repetitions: int | None = None,
    seed: int | None = None,
    temperature: float | None = None,
    grade: bool = True,
    capture_rl_tokens: bool = False,
    label: str | None = None,
    attempt: str | None = None,
) -> RolloutBatch:
    eff_task_ids = _check_train_task_ids(
        kernel,
        task_ids if task_ids is not None else (plan.task_ids if plan is not None else None),
    )
    eff_pool = task_pool if task_pool is not None else (plan.task_pool if plan is not None else None)
    _check_task_pool_decontamination(kernel, eff_pool)
    snap_ids = (snapshot_id,) if isinstance(snapshot_id, str) else tuple(snapshot_id)
    if not snap_ids:
        raise ValueError("rt.rollout requires at least one snapshot_id")
    started = time.perf_counter()
    eff_reps = (
        repetitions
        if repetitions is not None
        else (plan.repetitions if plan is not None and plan.repetitions != 1 else None)
    )
    eff_seed = plan.seed if plan is not None and seed is None else seed
    eff_temp = plan.temperature if plan is not None and temperature is None else temperature
    eff_grade = plan.grade if plan is not None and grade is True else grade
    eff_capture = plan.capture_rl_tokens if plan is not None and not capture_rl_tokens else capture_rl_tokens
    reuse_id = getattr(plan, "reuse_result_id", None) if plan is not None else None
    accepts_kwargs = _evaluate_supports_kwargs(kernel.evaluate)
    eval_extra: dict[str, Any] = {}
    if accepts_kwargs:
        eval_extra = {
            "seed": eff_seed,
            "temperature": eff_temp,
            "grade": eff_grade,
            "capture_rl_tokens": eff_capture,
        }
        if eff_reps is not None:
            eval_extra["repetitions"] = eff_reps
        if eff_pool is not None and eff_pool.tasks:
            from corsi.contracts.benchmark import Task

            converted = []
            for idx_task, row in enumerate(eff_pool.tasks):
                if hasattr(row, "task_id"):
                    converted.append(row)
                elif isinstance(row, Mapping):
                    tid = str(row.get("task_id", f"{eff_pool.pool_id}:{idx_task}"))
                    pub = dict(row.get("public_input")) if isinstance(row.get("public_input"), Mapping) else dict(row)
                    cid = str(
                        row.get("content_id")
                        or hashlib.sha256(json.dumps(pub, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:16]
                    )
                    converted.append(Task(task_id=tid, content_id=cid, split="train", public_input=pub))
            if converted:
                eval_extra["tasks_override"] = tuple(converted)
    items: list[dict] = []
    combined_scores: dict[str, float] = {}
    metrics_acc: dict[str, list[float]] = {}
    metrics: dict[str, float] = {}
    last_report: dict | None = None
    last_eval_id: str | None = None
    primary_metric = kernel.config.get("primary_metric") or "score"
    is_multi = len(snap_ids) > 1
    for idx, snap_id in enumerate(snap_ids):
        eval_id = key if not is_multi else f"{key}:{idx}"
        report = None
        archive = getattr(kernel, "archive", None)
        from corsi.substrate.storage.run_events import event_context

        ctx_token = None
        if attempt is not None:
            local_ctx = dict(event_context.get())
            local_ctx.setdefault("call_id", f"{attempt}:rollout")
            local_ctx.setdefault("attempt_id", attempt)
            local_ctx.setdefault("stage", "rollout")
            ctx_token = event_context.set(local_ctx)
        try:
            if reuse_id:
                report = _try_load_reusable_train_report(archive, reuse_id, snap_id)
                can_record_ref = report is not None and attempt is not None and archive is not None
                if can_record_ref and getattr(kernel, "journal", None) is not None:
                    kernel.journal.put(
                        f"{attempt}:rollout-reference",
                        dict(run_id=archive.run_id, evaluation_id=reuse_id),
                    )
            if report is None:
                report = _try_load_reusable_train_report(archive, eval_id, snap_id)
            if report is None:
                _check_not_cancelled(kernel)
                call_extra = dict(eval_extra)
                if accepts_kwargs:
                    call_extra["raise_on_stop"] = True
                    call_extra["accept_completed_on_stop"] = True
                report = kernel.evaluate(
                    eval_id,
                    snap_id,
                    "train",
                    attempt,
                    list(eff_task_ids) if eff_task_ids is not None else None,
                    **call_extra,
                )
                if not report.get("complete", True):
                    _check_not_cancelled(kernel)
        finally:
            if ctx_token is not None:
                event_context.reset(ctx_token)
        last_report = report
        last_eval_id = str(report.get("evaluation_id", eval_id))
        cond = report.get("conditions") or {}
        if cond.get("primary_metric"):
            primary_metric = str(cond["primary_metric"])
        snap_metrics = {str(k): float(v) for k, v in (report.get("metrics") or {}).items()}
        if is_multi:
            for mk, mv in snap_metrics.items():
                metrics_acc.setdefault(mk, []).append(mv)
        else:
            metrics = snap_metrics
        snap_task_scores: dict[str, float] = {}
        for item in report.get("items") or ():
            row_copy = dict(item)
            if is_multi:
                row_copy.setdefault("snapshot_id", snap_id)
            items.append(row_copy)
            tid = item.get("task_id")
            scores = item.get("scores") or {}
            if tid and scores:
                val = scores.get(primary_metric) if primary_metric in scores else next(iter(scores.values()))
                if val is not None:
                    snap_task_scores[str(tid)] = float(val)
                    score_key = f"{snap_id}:{tid}" if is_multi else str(tid)
                    combined_scores[score_key] = float(val)
        failed = not bool(report.get("complete", True))
        try:
            kernel.run_state.record(snap_id)
        except KeyError:
            kernel.run_state.register_root(snap_id)
        kernel.run_state.attach_rollout_scores(
            eval_id,
            snap_id,
            train_metrics=snap_metrics,
            train_task_scores=snap_task_scores,
            failed=failed,
        )
    if is_multi:
        metrics = {mk: sum(vals) / len(vals) for mk, vals in metrics_acc.items() if vals}
    rl_ref = (last_report or {}).get("rl_dataset_ref") if isinstance(last_report, Mapping) else None
    batch = RolloutBatch(
        key=key,
        snapshot_ids=snap_ids,
        evaluation_id=last_eval_id,
        items=tuple(items),
        metrics=metrics,
        per_task_scores=combined_scores,
        primary_metric=primary_metric,
        rl_dataset_ref=rl_ref,
        report=last_report,  # type: ignore[arg-type]
    )
    duration_ms = (time.perf_counter() - started) * 1000.0
    timeout_s = kernel.hooks.resolve_timeout("rollout", "rollout")
    kernel.hooks.emit_event(
        kernel.events,
        op_kind="rollout",
        slot="rollout",
        key=key,
        status="ok",
        duration_ms=duration_ms,
        extra={
            **kernel.hooks.attribution("rollout", "rollout"),
            "timeout_s": timeout_s,
            "repetitions": eff_reps if eff_reps is not None else 1,
            "seed": eff_seed,
            "temperature": eff_temp,
            "grade": eff_grade,
            "capture_rl_tokens": eff_capture,
            **({"label": label} if label else {}),
        },
    )
    return batch


def run_retain(
    kernel: Any,
    key: str,
    snapshot_id: str,
    *,
    parents: Sequence[str],
    kind: str = "promoted",
    evidence_ids: Sequence[str] = (),
    reason: str = "",
) -> CandidateRecord:
    record = kernel.run_state.retain(
        key,
        snapshot_id,
        parents=tuple(parents),
        kind=kind,
        evidence_ids=tuple(evidence_ids),
        reason=reason,
    )
    journal = getattr(kernel, "journal", None)
    archive = getattr(kernel, "archive", None)
    if journal is not None and archive is not None and callable(getattr(kernel, "snapshot_reference", None)):
        snap_ref = kernel.snapshot_reference(snapshot_id)
        if not archive.query(kind="snapshot_recorded", snapshot=snap_ref):
            if archive.get(f"{key}:start") is None:
                start_kwargs: dict[str, Any] = {"attempt_id": key, "metadata": {"retain": True}}
                if parents:
                    start_kwargs["parent"] = kernel.snapshot_reference(parents[0])
                journal.event(f"{key}:start", "attempt_started", **start_kwargs)
            journal.event(
                f"retain-snapshot:{key}",
                "snapshot_recorded",
                attempt_id=key,
                snapshot=snap_ref,
            )
    if kind == "promoted":
        from corsi.kernel.state.versions import promote

        promote(kernel, snapshot_id, key)
    timeout_s = kernel.hooks.resolve_timeout("retain", "retain")
    kernel.hooks.emit_event(
        kernel.events,
        op_kind="retain",
        slot="retain",
        key=key,
        status="ok",
        duration_ms=0.0,
        extra={
            **kernel.hooks.attribution("retain", "retain"),
            "timeout_s": timeout_s,
            "snapshot_id": snapshot_id,
            "kind": kind,
        },
    )
    return record


def _is_edit_op_spec(spec: OpSpec) -> bool:
    if spec.base_snapshot_id is None:
        return False
    if isinstance(spec.operator, Mapping):
        return True
    return callable(getattr(spec.operator, "edit", None))


def _item_runs_subprocess(item: Any, *, is_edit: bool) -> bool:
    if isinstance(item, Mapping):
        try:
            from corsi.kernel.runtime import operator_class

            cls = operator_class(item)
            return getattr(cls, "execution_mode", "subprocess") != "in_process"
        except (ImportError, AttributeError, KeyError, ValueError, TypeError):
            return True
    default_mode = "subprocess" if is_edit else "in_process"
    return getattr(item, "execution_mode", default_mode) == "subprocess"


def _spec_runs_subprocess(spec: OpSpec) -> bool:
    is_edit = _is_edit_op_spec(spec)
    op = spec.operator
    if isinstance(op, Sequence) and not isinstance(op, (str, bytes)):
        return any(_item_runs_subprocess(item, is_edit=is_edit) for item in op)
    return _item_runs_subprocess(op, is_edit=is_edit)


def run_map_ops(
    runtime: Any,
    key: str,
    specs: Sequence[OpSpec],
    *,
    max_concurrency: int | None = None,
) -> list[Any]:
    from corsi.orchestration.runtime import CallResult

    if not specs:
        return []
    kernel = getattr(runtime, "_kernel", None)
    journal = getattr(kernel, "journal", None) if kernel is not None else None
    plan_keys = [spec.key for spec in specs]
    if key and journal is not None and callable(getattr(journal, "get", None)):
        plan_key = f"batch:{key}:plan"
        saved_plan = journal.get(plan_key)
        if isinstance(saved_plan, Mapping):
            if saved_plan.get("keys") != plan_keys:
                raise ValueError(f"Batch identity conflict for {key!r}")
        elif callable(getattr(journal, "put", None)):
            journal.put(plan_key, {"keys": plan_keys})

    def _finish_batch(results: list[Any]) -> list[Any]:
        if key and journal is not None and callable(getattr(journal, "put", None)):
            result_key = f"batch:{key}:result"
            if journal.get(result_key) is None:
                journal.put(
                    result_key,
                    {
                        "keys": plan_keys,
                        "statuses": ["failed" if r.failed else "completed" for r in results],
                    },
                )
        return results

    def _execute_one(spec: OpSpec) -> Any:
        try:
            if _is_edit_op_spec(spec):
                value = runtime.edit(
                    spec.key,
                    spec.base_snapshot_id,
                    spec.operator,
                    request=spec.request,
                    origin_parent_id=spec.origin_parent_id,
                    slot=spec.slot or "optimize",
                    label=spec.label,
                    config_override=spec.config_override,
                    extra_inputs=spec.extra_inputs,
                )
            else:
                value = runtime.compute(
                    spec.key,
                    spec.operator,
                    request=spec.request,
                    target_snapshot_id=spec.target_snapshot_id,
                    slot=spec.slot,
                    role=spec.role,
                    label=spec.label,
                    config_override=spec.config_override,
                )
            return CallResult(key=spec.key, value=value)
        except BudgetExhausted:
            raise
        except Exception as exc:
            return CallResult(key=spec.key, error=exc)

    if len(specs) > 1:
        coordinator = getattr(kernel, "coordinator", None)
        can_coord = (
            kernel is not None
            and coordinator is not None
            and callable(getattr(coordinator, "run_calls", None))
        )
        if can_coord and any(_spec_runs_subprocess(spec) for spec in specs):
            eff_limit = (
                int(max_concurrency)
                if max_concurrency is not None
                else getattr(coordinator, "search_limit", len(specs))
            )
            if eff_limit is None or eff_limit > 1:
                from corsi.orchestration.runtime import _call_context

                def _make_factory(spec: OpSpec):
                    def _steps():
                        try:
                            steps_fn = getattr(runtime, "_op_spec_steps", None)
                            if callable(steps_fn):
                                value = yield from steps_fn(spec)
                            elif _is_edit_op_spec(spec):
                                value = yield from run_edit_steps(
                                    kernel,
                                    spec.key,
                                    spec.base_snapshot_id,
                                    spec.operator,
                                    request=spec.request,
                                    origin_parent_id=spec.origin_parent_id,
                                    slot=spec.slot or "optimize",
                                    label=spec.label,
                                    config_override=spec.config_override,
                                    extra_inputs=spec.extra_inputs,
                                )
                            else:
                                value = yield from run_compute_steps(
                                    kernel,
                                    spec.key,
                                    spec.operator,
                                    request=spec.request,
                                    target_snapshot_id=spec.target_snapshot_id,
                                    slot=spec.slot,
                                    role=spec.role,
                                    label=spec.label,
                                    config_override=spec.config_override,
                                )
                            return CallResult(key=spec.key, value=value)
                        except BudgetExhausted:
                            raise
                        except Exception as exc:
                            return CallResult(key=spec.key, error=exc)

                    return _steps

                factories = [_make_factory(spec) for spec in specs]
                qualify_key = getattr(runtime, "_qualify_op_key", lambda k: k)
                contexts = [_call_context(kernel, qualify_key(spec.key)) for spec in specs]
                return _finish_batch(list(coordinator.run_calls(factories, limit=eff_limit, contexts=contexts)))
        if max_concurrency is not None and max_concurrency > 1:
            with ThreadPoolExecutor(max_workers=int(max_concurrency)) as pool:
                return _finish_batch(list(pool.map(_execute_one, specs)))
    return _finish_batch([_execute_one(spec) for spec in specs])


def run_select_final_on_val(
    kernel: Any,
    runtime: Any,
    key: str,
    *,
    root: str,
    candidates: Sequence[str],
    top_k: int | None = None,
    direction: str | None = None,
) -> dict[str, Any]:
    capped_candidates = list(candidates[:top_k]) if (top_k is not None and top_k > 0) else list(candidates)
    pool = list(dict.fromkeys((*capped_candidates, root)))
    primary_metric = kernel.config.get("primary_metric")
    resolved_direction = direction if direction in ("maximize", "minimize") else _resolve_direction(kernel)
    sign = 1.0 if resolved_direction == "maximize" else -1.0
    scores: list[tuple[str, float, str, dict[str, Any] | None]] = []
    unevaluated: list[tuple[int, str]] = []
    for idx, snap_id in enumerate(pool):
        val = runtime.state.val_score(snap_id)
        if val is None:
            unevaluated.append((idx, snap_id))
            continue
        metric_val = _extract_metric_value(val.metrics, primary_metric)
        if metric_val is not None:
            scores.append((snap_id, metric_val, val.evaluation_id, None))
    for idx, snap_id in unevaluated:
        try:
            report = runtime.evaluate(f"{key}:{idx}", snap_id, "val")
        except BudgetExhausted:
            break
        val = runtime.state.val_score(snap_id)
        if val is None:
            if (
                not isinstance(report, Mapping)
                or report.get("complete") is not True
                or not isinstance(report.get("metrics"), Mapping)
            ):
                continue
            metric_val = _extract_metric_value(report.get("metrics"), primary_metric)
            if metric_val is None:
                continue
            scores.append((snap_id, metric_val, str(report.get("evaluation_id", "")), dict(report)))
            continue
        metric_val = _extract_metric_value(val.metrics, primary_metric)
        if metric_val is None:
            continue
        scores.append((snap_id, metric_val, val.evaluation_id, report))
    if not scores:
        return {
            "selected_snapshot_id": root,
            "score": 0.0,
            "evaluation_id": "",
            "selected_evaluation": None,
            "candidates": [asdict(s) if hasattr(s, "__dataclass_fields__") else s for s in pool],
        }
    best_id, best_score, best_eval_id, best_report = max(scores, key=lambda item: sign * item[1])
    if best_report is None and best_eval_id and getattr(kernel, "archive", None) is not None:
        try:
            from corsi.kernel.evaluation.evaluation_records import EvaluationRecorder

            loaded = EvaluationRecorder(kernel.archive).load(best_eval_id)
            if loaded:
                best_report = loaded[-1].get("report")
        except (OSError, ValueError, KeyError, AttributeError):
            best_report = None
    return {
        "selected_snapshot_id": best_id,
        "score": best_score,
        "evaluation_id": best_eval_id,
        "selected_evaluation": best_report,
        "candidates": [asdict(s) if hasattr(s, "__dataclass_fields__") else s for s in pool],
    }
