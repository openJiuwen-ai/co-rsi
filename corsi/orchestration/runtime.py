# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Managed orthogonal operator execution, WorkStream dispatch and stage scoping."""

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, replace
from types import MappingProxyType

from corsi.contracts.interfaces import StatePermissionError
from corsi.contracts.models import Decision, ScopeSpec
from corsi.contracts.validation import InvalidEvaluationResult, InvalidOperatorOutput
from corsi.kernel.dispatch.worker import ExecutionFailed
from corsi.substrate.storage.run_events import event_operation
from corsi.substrate.storage.scope_guard import ScopeGuard
from corsi.substrate.storage.snapshot_store import ScopeViolation

from .lifecycle import RuntimeLifecycleMixin, _check_search_split

_BUSINESS_FAILURES = (
    ExecutionFailed,
    InvalidOperatorOutput,
    InvalidEvaluationResult,
    ScopeViolation,
    StatePermissionError,
    TimeoutError,
)


@dataclass(frozen=True)
class CallResult:
    """Result envelope returned by asynchronous coordinator handles and map_ops."""

    key: str
    value: object = None
    error: Exception | None = None

    @property
    def failed(self):
        return self.error is not None


def _check_submission_key(key):
    if not isinstance(key, str) or not key or key.startswith("runtime:"):
        raise ValueError("Expected a nonempty logical submission key")


def _call_context(kernel, key):
    return dict(
        call_id=key,
        trace_id=hashlib.sha256(kernel.archive.run_id.encode()).hexdigest()[:32],
        span_id=hashlib.sha256(key.encode()).hexdigest()[:16],
    )


def _validate_work_request(runtime, request):
    kind = request.get("kind")
    if kind == "compute":
        required = {"key", "kind", "slot", "request"}
        allowed = required | {"role", "target_snapshot_id", "config_override", "parent_generation"}
        if not required <= request.keys() or not request.keys() <= allowed:
            raise ValueError("Compute work requests require key, slot, and request")
        slot = request["slot"]
        if not isinstance(slot, str) or slot not in runtime.resolve_operators():
            raise ValueError(f"Unknown compute operator slot: {slot!r}")
        return request
    if kind == "edit":
        required = {"key", "kind", "parent_id", "task"}
        allowed = required | {"slot", "origin_parent_id", "scope_override", "config_override", "parent_generation"}
        if not required <= request.keys() or not request.keys() <= allowed:
            raise ValueError("Edit work requests require key, parent_id, and task")
        slot = request.get("slot", "optimize")
        if not isinstance(slot, str) or slot not in runtime.resolve_operators():
            raise ValueError(f"Unknown edit operator slot: {slot!r}")
        return request
    if kind == "rollout":
        required = {"key", "kind", "snapshot_id"}
        allowed = required | {"task_ids", "attempt", "parent_generation"}
        if not required <= request.keys() or not request.keys() <= allowed:
            raise ValueError("Rollout work requests require key and snapshot_id")
        return request
    if kind == "evaluate":
        if not {"snapshot_id", "split"} <= request.keys():
            raise ValueError("Evaluate work requests require snapshot_id and split")
        _check_search_split(request["split"])
        allowed = {
            "key",
            "kind",
            "snapshot_id",
            "split",
            "attempt",
            "task_ids",
            "deadline",
            "tasks_override",
            "parallelism",
            "dispatch_group",
            "parent_generation",
        }
        if not request.keys() <= allowed:
            raise ValueError("Evaluate work requests require public evaluation parameters")
        return request
    raise ValueError(f"Unknown work stream request kind: {kind!r}")


def _is_work_started(kernel, managed_key, request):
    from corsi.kernel.evaluation.evaluation_records import EvaluationRecorder
    from corsi.orchestration.subprocess_exec import _execution_id

    kind = request["kind"]
    if kind in ("evaluate", "rollout"):
        return bool(EvaluationRecorder(kernel.archive).load(managed_key))
    if kernel.journal.get(f"prim:{kind}:{managed_key}") is not None:
        return True
    executor = getattr(kernel, "executor", None)
    if executor is not None and callable(getattr(executor, "recover", None)):
        return executor.recover(f"{_execution_id(kernel, kind, managed_key)}:0") is not None
    return False


def _submit_work_request(runtime, kernel, work_key, request, settle_cancelled):
    from corsi.contracts.evaluation import RolloutBatch
    from corsi.orchestration.primitives import _check_train_task_ids, run_compute_steps, run_edit_steps

    kind = request["kind"]
    if kind == "compute":
        canonical_slot = request["slot"]
        operator = runtime.resolve_operators()[canonical_slot]
        exec_slot = runtime.resolve_exec_slot(canonical_slot)

        def compute_steps():
            try:
                value = yield from run_compute_steps(
                    kernel,
                    work_key,
                    operator,
                    request=request["request"],
                    target_snapshot_id=request.get("target_snapshot_id"),
                    slot=exec_slot,
                    role=request.get("role"),
                    config_override=request.get("config_override"),
                )
            except _BUSINESS_FAILURES as exc:
                return CallResult(work_key, error=exc)
            return CallResult(work_key, value=value)

        return kernel.coordinator.submit(
            work_key,
            compute_steps,
            context=_call_context(kernel, work_key),
            settle_cancelled=settle_cancelled,
        )
    if kind == "edit":
        canonical_slot = request.get("slot", "optimize")
        editor = runtime.resolve_operators()[canonical_slot]
        exec_slot = runtime.resolve_exec_slot(canonical_slot)

        def edit_steps():
            try:
                value = yield from run_edit_steps(
                    kernel,
                    work_key,
                    request["parent_id"],
                    editor,
                    request=request["task"],
                    origin_parent_id=request.get("origin_parent_id"),
                    scope_override=request.get("scope_override"),
                    slot=exec_slot,
                    config_override=request.get("config_override"),
                )
            except _BUSINESS_FAILURES as exc:
                return CallResult(work_key, error=exc)
            return CallResult(work_key, value=value)

        return kernel.coordinator.submit(
            work_key,
            edit_steps,
            context=_call_context(kernel, work_key),
            settle_cancelled=settle_cancelled,
        )
    if kind == "rollout":
        snap_id = request["snapshot_id"]
        task_ids = _check_train_task_ids(kernel, request.get("task_ids"))
        attempt = request.get("attempt")

        def rollout_steps():
            try:
                report = yield from kernel.submitted_evaluation_steps(
                    work_key,
                    snap_id,
                    "train",
                    attempt,
                    list(task_ids) if task_ids is not None else None,
                    raise_on_stop=True,
                )
                primary_metric = kernel.config.get("primary_metric") or "score"
                cond = report.get("conditions") or {}
                if cond.get("primary_metric"):
                    primary_metric = str(cond["primary_metric"])
                snap_metrics = {str(k): float(v) for k, v in (report.get("metrics") or {}).items()}
                task_scores = {}
                for item in report.get("items") or ():
                    tid = item.get("task_id")
                    scores = item.get("scores") or {}
                    if tid and scores:
                        val = scores.get(primary_metric) if primary_metric in scores else next(iter(scores.values()))
                        if val is not None:
                            task_scores[str(tid)] = float(val)
                try:
                    kernel.run_state.record(snap_id)
                except KeyError:
                    kernel.run_state.register_root(snap_id)
                kernel.run_state.attach_rollout_scores(
                    str(report.get("evaluation_id", work_key)),
                    snap_id,
                    train_metrics=snap_metrics,
                    train_task_scores=task_scores,
                    failed=not bool(report.get("complete", True)),
                )
                batch = RolloutBatch(
                    key=work_key,
                    snapshot_ids=(snap_id,),
                    evaluation_id=str(report.get("evaluation_id", work_key)),
                    items=tuple(dict(item) for item in (report.get("items") or ())),
                    metrics=snap_metrics,
                    per_task_scores=task_scores,
                    primary_metric=primary_metric,
                    report=report,
                )
            except _BUSINESS_FAILURES as exc:
                return CallResult(work_key, error=exc)
            return CallResult(work_key, value=batch)

        return kernel.coordinator.submit(
            work_key,
            rollout_steps,
            context=_call_context(kernel, work_key),
            settle_cancelled=settle_cancelled,
        )
    options = {k: v for k, v in request.items() if k not in {"kind", "key", "parent_generation"}}
    return _submit_evaluation(kernel, work_key, settle_cancelled=settle_cancelled, **options)


def _submit_evaluation(
    kernel, key, snapshot_id, split, attempt=None, task_ids=None, *, settle_cancelled=False, **options
):
    _check_search_split(split)
    _check_submission_key(key)

    def steps():
        try:
            report = yield from kernel.submitted_evaluation_steps(key, snapshot_id, split, attempt, task_ids, **options)
        except _BUSINESS_FAILURES as exc:
            return CallResult(key, error=exc)
        return CallResult(key, value=report)

    return kernel.coordinator.submit(key, steps, context=_call_context(kernel, key), settle_cancelled=settle_cancelled)


class OrchestrationRuntime(RuntimeLifecycleMixin):
    """Single-track orchestration runtime exposing orthogonal primitives and RunState."""

    def __init__(self, kernel):
        self._kernel = kernel
        self._searches = set()
        self.operators = MappingProxyType(kernel.operators)

    @property
    def open_streams(self):
        """Return the shared set of currently open WorkStream names."""
        return self._searches

    @property
    def run_id(self):
        return self._kernel.archive.run_id

    @property
    def scope_spec(self):
        """Return the run Scope from which composite stages derive narrower scopes."""
        return self._kernel.scope.spec

    @property
    def state(self):
        """Return the run-scoped five-in-one RunState facade."""
        return self._kernel.run_state

    @property
    def budget(self):
        """Return a read-only snapshot of metering budget state."""
        return self._kernel.budget_snapshot()

    def resolve_operators(self):
        """Instantiate bound operator specs (including filter lists and extended readonly roles)."""
        from corsi.kernel.evaluation.managed import construct

        resolved = {}
        for slot, spec in self._kernel.operators.items():
            if isinstance(spec, list):
                resolved[slot] = [construct(item) for item in spec]
            else:
                resolved[slot] = construct(spec)
        return resolved

    @staticmethod
    def resolve_exec_slot(slot: str) -> str:
        """Return the concrete execution slot name for a canonical slot."""
        return slot

    def operator_spec(self, slot: str):
        """Return the configured operator binding spec for a slot, if present."""
        return self._kernel.operators.get(slot)

    def train_task_ids(self) -> tuple[str, ...]:
        """Return Train split task IDs declared on the active Kernel."""
        return tuple(
            task.task_id
            for task in getattr(self._kernel, "tasks", ())
            if getattr(task, "split", "") == "train"
        )

    def optimization_direction(self, default: str = "maximize") -> str:
        """Return resolved optimization direction ('maximize' or 'minimize')."""
        from .primitives import _resolve_direction

        return _resolve_direction(self._kernel, default=default)

    def rng(self, step_key: str):
        """Return a deterministic random.Random seeded from run_seed and step_key."""
        from .primitives import deterministic_rng

        return deterministic_rng(int(self._kernel.config.get("run_seed", 0)), step_key)

    @event_operation
    def compute(
        self,
        key,
        operator,
        *,
        request,
        target_snapshot_id=None,
        slot=None,
        role=None,
        label=None,
        config_override=None,
    ):
        """Run a managed ReadOperator (or Filter sequence) via orthogonal primitives."""
        from .primitives import run_compute

        return run_compute(
            self._kernel,
            key,
            operator,
            request=request,
            target_snapshot_id=target_snapshot_id,
            slot=slot,
            role=role,
            label=label,
            config_override=config_override,
        )

    @event_operation
    def submit_compute(
        self,
        key,
        operator,
        *,
        request,
        target_snapshot_id=None,
        slot=None,
        role=None,
        label=None,
        config_override=None,
        settle_cancelled=False,
    ):
        """Queue a managed ReadOperator call and return its coordinator handle."""
        from .primitives import run_compute_steps

        _check_submission_key(key)

        def _steps():
            try:
                value = yield from run_compute_steps(
                    self._kernel,
                    key,
                    operator,
                    request=request,
                    target_snapshot_id=target_snapshot_id,
                    slot=slot,
                    role=role,
                    label=label,
                    config_override=config_override,
                )
            except _BUSINESS_FAILURES as exc:
                return CallResult(key, error=exc)
            return CallResult(key, value=value)

        return self._kernel.coordinator.submit(
            key,
            _steps,
            context=_call_context(self._kernel, key),
            settle_cancelled=settle_cancelled,
        )

    @event_operation
    def edit(
        self,
        key,
        base_snapshot,
        editor,
        *,
        request,
        origin_parent_id=None,
        scope_override=None,
        slot="optimize",
        label=None,
        config_override=None,
        extra_inputs=None,
    ):
        """Run an EditOperator in an isolated workspace and record a scratch candidate."""
        from .primitives import run_edit

        return run_edit(
            self._kernel,
            key,
            base_snapshot,
            editor,
            request=request,
            origin_parent_id=origin_parent_id,
            scope_override=scope_override,
            slot=slot,
            label=label,
            config_override=config_override,
            extra_inputs=extra_inputs,
        )

    @event_operation
    def submit_edit(
        self,
        key,
        base_snapshot,
        editor,
        *,
        request,
        origin_parent_id=None,
        scope_override=None,
        slot="optimize",
        label=None,
        config_override=None,
        extra_inputs=None,
        settle_cancelled=False,
    ):
        """Queue a managed EditOperator call and return its coordinator handle."""
        from .primitives import run_edit_steps

        _check_submission_key(key)

        def _steps():
            try:
                value = yield from run_edit_steps(
                    self._kernel,
                    key,
                    base_snapshot,
                    editor,
                    request=request,
                    origin_parent_id=origin_parent_id,
                    scope_override=scope_override,
                    slot=slot,
                    label=label,
                    config_override=config_override,
                    extra_inputs=extra_inputs,
                )
            except _BUSINESS_FAILURES as exc:
                return CallResult(key, error=exc)
            return CallResult(key, value=value)

        return self._kernel.coordinator.submit(
            key,
            _steps,
            context=_call_context(self._kernel, key),
            settle_cancelled=settle_cancelled,
        )

    @event_operation
    def rollout(
        self,
        key,
        snapshot_id,
        *,
        plan=None,
        task_ids=None,
        task_pool=None,
        repetitions=None,
        seed=None,
        temperature=None,
        grade=True,
        capture_rl_tokens=False,
        label=None,
        attempt=None,
    ):
        """Run exploration sampling on Train only and attach scores to RunState."""
        from .primitives import run_rollout

        return run_rollout(
            self._kernel,
            key,
            snapshot_id,
            plan=plan,
            task_ids=task_ids,
            task_pool=task_pool,
            repetitions=repetitions,
            seed=seed,
            temperature=temperature,
            grade=grade,
            capture_rl_tokens=capture_rl_tokens,
            label=label,
            attempt=attempt,
        )

    @event_operation
    def retain(
        self,
        key,
        snapshot_id,
        *,
        parents,
        kind="promoted",
        evidence_ids=(),
        reason="",
    ):
        """Promote a scratch candidate to tier='retained' in-place and upgrade its pin."""
        from .primitives import run_retain

        return run_retain(
            self._kernel,
            key,
            snapshot_id,
            parents=parents,
            kind=kind,
            evidence_ids=evidence_ids,
            reason=reason,
        )

    @event_operation
    def work_stream(self, name, initial=(), *, window_size=None, max_staleness=None):
        """Open or recover a business-stateless durable WorkStream."""
        from corsi.kernel.scheduling.stream import WorkStream

        return WorkStream(
            name,
            initial,
            kernel=self._kernel,
            open_streams=self.open_streams,
            submit_work=lambda work_key, request, settle: _submit_work_request(
                self, self._kernel, work_key, request, settle
            ),
            is_started=lambda managed_key, request: _is_work_started(self._kernel, managed_key, request),
            validate_request=lambda request: _validate_work_request(self, request),
            window_size=window_size,
            max_staleness=max_staleness,
        )

    @staticmethod
    def _qualify_op_key(key: str) -> str:
        return key

    def _op_spec_steps(self, spec):
        from .primitives import _is_edit_op_spec, run_compute_steps, run_edit_steps

        if _is_edit_op_spec(spec):
            return (
                yield from run_edit_steps(
                    self._kernel,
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
            )
        return (
            yield from run_compute_steps(
                self._kernel,
                spec.key,
                spec.operator,
                request=spec.request,
                target_snapshot_id=spec.target_snapshot_id,
                slot=spec.slot,
                role=spec.role,
                label=spec.label,
                config_override=spec.config_override,
            )
        )

    @event_operation
    def map_ops(self, key, specs, *, max_concurrency=None):
        """Dispatch a wave of OpSpec calls and return CallResult rows in order."""
        from .primitives import run_map_ops

        return run_map_ops(self, key, specs, max_concurrency=max_concurrency)

    @event_operation
    def select_final_on_val(self, key, *, root, candidates, top_k=None, direction=None):
        """Evaluate missing validation scores and select the best candidate."""
        from .primitives import run_select_final_on_val

        return run_select_final_on_val(
            self._kernel,
            self,
            key,
            root=root,
            candidates=candidates,
            top_k=top_k,
            direction=direction,
        )

    @event_operation
    def submit_evaluation(self, key, snapshot_id, split, attempt=None, task_ids=None, **options):
        """Queue a managed evaluation whose handle returns a CallResult."""
        return _submit_evaluation(self._kernel, key, snapshot_id, split, attempt, task_ids, **options)

    @event_operation
    def wait_any(self, handles):
        """Drive managed work and return the first finished handle in the given set."""
        return self._kernel.coordinator.wait_any(handles)

    def cancel(self, handle):
        """Request cancellation. Wait for the handle to observe its terminal state."""
        return self._kernel.coordinator.cancel(handle)


class ScopedRuntime:
    """Stage-isolated runtime view with narrowed Scope, mapped operators and namespaced keys."""

    def __init__(
        self,
        base_runtime: OrchestrationRuntime,
        *,
        stage_id: str,
        cycle_index: int,
        phase: str,
        base_attempt: int,
        stage_max_attempts: int,
        global_remaining_attempts: int | None = None,
        early_stop_stall: int | None = None,
        role_map: dict[str, str] | None = None,
        scope_spec=None,
        initial_run_root: str | None = None,
        coevolution_handoff: dict | None = None,
        step_index: int | None = None,
    ):
        self._base = base_runtime
        self._kernel = base_runtime._kernel  # noqa: SLF001 - same-module scoped view
        self.stage_id = stage_id
        self.cycle_index = cycle_index
        self.phase = phase
        self._base_attempt = base_attempt
        self._stage_max_attempts = stage_max_attempts
        self._global_remaining = global_remaining_attempts
        self._early_stop_stall = early_stop_stall
        self._initial_run_root = initial_run_root
        self._coevolution_handoff = dict(coevolution_handoff) if coevolution_handoff else None
        self.step_index = step_index
        self._prefix = (
            f"s{step_index}:c{cycle_index}:{stage_id}" if step_index is not None else f"c{cycle_index}:{stage_id}"
        )
        self._attempt_tag = f"-c{cycle_index}-{stage_id}"
        self._role_map = dict(role_map or {})
        self._scope_spec = ScopeSpec(**scope_spec) if isinstance(scope_spec, Mapping) else scope_spec
        self._scope_guard = ScopeGuard(self._scope_spec) if self._scope_spec is not None else self._kernel.scope
        mapped_ops = {}
        raw_ops = self._kernel.operators
        for slot in dict.fromkeys((*tuple(k for k in raw_ops if not k.startswith("stage.")), *self._role_map.keys())):
            target_key = self._role_map.get(slot, slot)
            spec = raw_ops.get(target_key, raw_ops.get(slot))
            if spec is not None:
                mapped_ops[slot] = spec
        self.operators = MappingProxyType(mapped_ops)

        self._observed_attempts: set[str] = set()
        self._observed_retains: set[str] = set()
        self._retain_counted_step = False
        self.executed_attempts = 0
        self.promoted_count = 0
        self.stall_rounds = 0
        self.filter_reject_count = 0
        self.gate_reject_count = 0
        self.qualified_attempts: list[str] = []
        self.last_diagnosis = None
        self.last_rollout_report = None

    @property
    def max_attempts(self) -> int:
        if self._global_remaining is None:
            return self._stage_max_attempts
        return min(self._stage_max_attempts, max(0, self._global_remaining))

    @property
    def run_seed(self) -> int:
        return int(self.config.get("run_seed", 0))

    @property
    def scope_spec(self):
        """Return the narrowed ScopeSpec active for this stage."""
        return self._scope_spec if self._scope_spec is not None else self._base.scope_spec

    def rounds(self, method, start=0, *, divisor=1, limit="run"):
        # Each sub-orchestrator owns its local iteration budget.
        ceiling = self.max_attempts // divisor
        if isinstance(limit, int):
            ceiling = min(ceiling, limit)
        yield from range(start, ceiling)

    def _qualify_attempt(self, attempt: str) -> str:
        if not isinstance(attempt, str) or not attempt.startswith("attempt-"):
            return attempt
        if attempt.endswith(self._attempt_tag):
            return attempt
        parts = attempt.split("-", 2)
        local_idx = int(parts[1])
        suffix = f"-{parts[2]}" if len(parts) > 2 else ""
        return f"attempt-{self._base_attempt + local_idx}{suffix}{self._attempt_tag}"

    def _qualify_key(self, key: str) -> str:
        if key.startswith("attempt-") and ":" in key:
            att, rest = key.split(":", 1)
            return f"{self._qualify_attempt(att)}:{rest}"
        if key.startswith(f"{self._prefix}:"):
            return key
        return f"{self._prefix}:{key}"

    def _resolve_scope_override(self, base_snapshot, scope_override):
        if scope_override is not None and self._scope_spec is not None:
            from corsi.orchestration.primitives import _validate_scope_override

            base_snap = self._kernel.snapshots.load(base_snapshot)
            return _validate_scope_override(self._scope_guard, scope_override, base_snap).spec
        return scope_override if scope_override is not None else self._scope_spec

    def _phase_config(self, config_override):
        merged = {
            "composite_phase": self.phase,
            "composite_stage": self.stage_id,
            "composite_cycle": self.cycle_index,
        }
        if config_override:
            merged.update(config_override)
        return merged

    def _phase_extra(self, extra_inputs):
        merged = {
            "composite_phase": self.phase,
            "composite_stage": self.stage_id,
            "composite_cycle": self.cycle_index,
        }
        if self._coevolution_handoff:
            merged["coevolution_handoff"] = dict(self._coevolution_handoff)
        if extra_inputs:
            merged.update(extra_inputs)
        return merged

    def _phase_request(self, request):
        from dataclasses import is_dataclass

        if is_dataclass(request) and hasattr(request, "extra"):
            raw = getattr(request, "extra", None)
            extra = self._phase_extra(raw if isinstance(raw, Mapping) else None)
            return replace(request, extra=extra)
        return request

    def observe_step(self, *, retained: bool) -> None:
        """Record one completed orthogonal orchestrator step for stage caps and stall detection."""
        self.executed_attempts += 1
        already_counted = self._retain_counted_step
        self._retain_counted_step = False
        if retained:
            if not already_counted:
                self.promoted_count += 1
            self.stall_rounds = 0
        else:
            self.stall_rounds += 1

    def _observe_terminal(self, qualified_attempt: str, status: str) -> None:
        if qualified_attempt in self._observed_attempts:
            return
        self._observed_attempts.add(qualified_attempt)
        self.qualified_attempts.append(qualified_attempt)
        self.executed_attempts += 1
        if status in ("promoted", "admitted", "updated"):
            self.promoted_count += 1
            self.stall_rounds = 0
        else:
            self.stall_rounds += 1
            if status == "rejected_filter":
                self.filter_reject_count += 1
            elif status == "rejected_gate":
                self.gate_reject_count += 1

    def _prior_validation(self, key, snapshot_id):
        """Reuse only the run baseline or the child evidence of a committed promotion."""
        from corsi.kernel.evaluation.evaluation_records import EvaluationRecorder

        reference_key = f"{key}-reference"
        saved = self._base.load_record(reference_key)
        baseline = self._base.evaluation_report("baseline")
        if saved is not None:
            report = self._base.evaluation_report(saved["evaluation_id"])
        else:
            # Resume an older independent evaluation, even if only its plan was written.
            if EvaluationRecorder(self._kernel.archive).load(key):
                return None
            report = self._promotion_report(snapshot_id, baseline)
        if report is None:
            return None
        if (report["snapshot_id"], report["split"], report["complete"], report["conditions"]) != (
            snapshot_id,
            "val",
            True,
            baseline["conditions"],
        ):
            if saved is not None:
                raise ValueError("Evaluation identity conflicts with its persisted reference")
            return None
        self._base.record(reference_key, dict(evaluation_id=report["evaluation_id"]))
        return report

    def _promotion_report(self, snapshot_id, baseline):
        if snapshot_id == baseline["snapshot_id"]:
            return baseline
        snapshot = self._kernel.snapshot_reference(snapshot_id)
        promotions = self._kernel.archive.query(
            kind="attempt_finished",
            status="promoted",
            snapshot=snapshot,
        )
        for row in promotions:
            event = row["event"]
            refs = event.get("evaluation_refs", ())
            if event.get("candidate") == snapshot and len(refs) == 2:
                return self._base.evaluation_report(refs[1]["evaluation_id"])
        return None

    def _evaluation_key(self, key, snapshot_id):
        if key == "baseline" and self._initial_run_root is not None and snapshot_id == self._initial_run_root:
            return key
        return self._qualify_key(key)

    def evaluate(self, key, snapshot_id, split, attempt=None, task_ids=None, **options):
        q_att = self._qualify_attempt(attempt) if isinstance(attempt, str) else attempt
        if key == "baseline" and self._initial_run_root is not None and snapshot_id == self._initial_run_root:
            return self._base.evaluate("baseline", snapshot_id, split, attempt=q_att, task_ids=task_ids, **options)
        qualified = self._qualify_key(key)
        if key == "baseline" and (split, attempt, task_ids, options) == ("val", None, None, {}):
            report = self._prior_validation(qualified, snapshot_id)
            if report is not None:
                return report
        elif key == "baseline" and self._base.load_record(f"{qualified}-reference") is not None:
            raise ValueError("Evaluation identity conflicts with its persisted reference")
        return self._base.evaluate(qualified, snapshot_id, split, attempt=q_att, task_ids=task_ids, **options)

    def run_sandbox_hook(self, key, snapshot_id, entrypoint, payload, *, function_name="run", timeout=10.0):
        return self._base.run_sandbox_hook(
            self._qualify_key(key),
            snapshot_id,
            entrypoint,
            payload,
            function_name=function_name,
            timeout=timeout,
        )

    def evaluate_ensemble(
        self,
        evaluation_id,
        aggregator_snapshot_id,
        member_eval_ids,
        split,
        *,
        attempt=None,
        task_ids=None,
        entrypoint="ensemble.py",
        function_name="ensemble",
        timeout=10.0,
    ):
        from corsi.kernel.evaluation.evaluation_records import EvaluationRecorder

        resolved_members = tuple(
            member_id if EvaluationRecorder(self._kernel.archive).load(member_id) else self._qualify_key(member_id)
            for member_id in member_eval_ids
        )
        qualified_attempt = self._qualify_attempt(attempt) if isinstance(attempt, str) else attempt
        return self._base.evaluate_ensemble(
            self._evaluation_key(evaluation_id, aggregator_snapshot_id),
            aggregator_snapshot_id,
            resolved_members,
            split,
            attempt=qualified_attempt,
            task_ids=task_ids,
            entrypoint=entrypoint,
            function_name=function_name,
            timeout=timeout,
        )

    def submit_evaluation(self, key, snapshot_id, split, attempt=None, task_ids=None, **options):
        return self._submit_evaluation(key, snapshot_id, split, attempt, task_ids, **options)

    def _submit_evaluation(self, key, snapshot_id, split, attempt=None, task_ids=None, **options):
        return _submit_evaluation(
            self._kernel,
            self._evaluation_key(key, snapshot_id),
            snapshot_id,
            split,
            attempt=self._qualify_attempt(attempt),
            task_ids=task_ids,
            **options,
        )

    @event_operation
    def work_stream(self, name, initial=(), *, window_size=None, max_staleness=None):
        """Open or recover a stage-namespaced business-stateless WorkStream."""
        from corsi.kernel.scheduling.stream import WorkStream

        def _submit(work_key, request, settle):
            q_key = self._qualify_key(work_key)
            q_req = dict(request)
            if isinstance(q_req.get("attempt"), str):
                q_req["attempt"] = self._qualify_attempt(q_req["attempt"])
            q_req["config_override"] = self._phase_config(q_req.get("config_override"))
            if q_req.get("kind") == "edit":
                if "origin_parent_id" not in q_req:
                    q_req["origin_parent_id"] = q_req.get("parent_id")
                q_req["scope_override"] = self._resolve_scope_override(q_req["parent_id"], q_req.get("scope_override"))
            return _submit_work_request(self, self._kernel, q_key, q_req, settle)

        return WorkStream(
            name,
            initial,
            kernel=self._kernel,
            open_streams=self._base.open_streams,
            submit_work=_submit,
            is_started=lambda managed_key, request: _is_work_started(self._kernel, managed_key, request),
            validate_request=lambda request: _validate_work_request(self, request),
            qualify_key=self._qualify_key,
            window_size=window_size,
            max_staleness=max_staleness,
        )

    def resolve_operators(self):
        """Instantiate stage-scoped operators using role_map with root fallback."""
        from corsi.kernel.evaluation.managed import construct

        resolved = {}
        for slot, spec in self.operators.items():
            if isinstance(spec, list):
                resolved[slot] = [construct(item) for item in spec]
            else:
                resolved[slot] = construct(spec)
        return resolved

    def resolve_exec_slot(self, slot: str) -> str:
        """Return the stage-mapped execution slot name for a canonical slot."""
        return self._role_map.get(slot, slot)

    def operator_spec(self, slot: str):
        """Return the configured operator binding spec for a stage slot with root fallback."""
        mapped = self._role_map.get(slot, slot)
        spec = self._base.operator_spec(mapped)
        return spec if spec is not None else self._base.operator_spec(slot)

    @event_operation
    def compute(
        self,
        key,
        operator,
        *,
        request,
        target_snapshot_id=None,
        slot=None,
        role=None,
        label=None,
        config_override=None,
    ):
        """Run a stage-namespaced ReadOperator while preserving semantic role permissions."""
        from corsi.orchestration.primitives import infer_role

        q_key = self._qualify_key(key)
        mapped_slot = self._role_map.get(slot, slot) if slot else None
        eff_role = infer_role(operator, role=role, slot=slot)
        result = self._base.compute(
            q_key,
            operator,
            request=self._phase_request(request),
            target_snapshot_id=target_snapshot_id,
            slot=mapped_slot,
            role=eff_role,
            label=label,
            config_override=self._phase_config(config_override),
        )
        if eff_role == "diagnose":
            self.last_diagnosis = result
        elif eff_role == "filter" and isinstance(result, Decision) and not result.accepted:
            self.filter_reject_count += 1
        elif eff_role == "gate" and isinstance(result, Decision) and not result.accepted:
            self.gate_reject_count += 1
        return result

    @event_operation
    def submit_compute(
        self,
        key,
        operator,
        *,
        request,
        target_snapshot_id=None,
        slot=None,
        role=None,
        label=None,
        config_override=None,
        settle_cancelled=False,
    ):
        """Queue a stage-namespaced ReadOperator call preserving semantic role permissions."""
        from corsi.orchestration.primitives import infer_role

        q_key = self._qualify_key(key)
        mapped_slot = self._role_map.get(slot, slot) if slot else None
        eff_role = infer_role(operator, role=role, slot=slot)
        return self._base.submit_compute(
            q_key,
            operator,
            request=self._phase_request(request),
            target_snapshot_id=target_snapshot_id,
            slot=mapped_slot,
            role=eff_role,
            label=label,
            config_override=self._phase_config(config_override),
            settle_cancelled=settle_cancelled,
        )

    @event_operation
    def edit(
        self,
        key,
        base_snapshot,
        editor,
        *,
        request,
        origin_parent_id=None,
        scope_override=None,
        slot="optimize",
        label=None,
        config_override=None,
        extra_inputs=None,
    ):
        """Run a stage-scoped EditOperator enforcing narrowed ScopeSpec (Invariant I-1)."""
        return self._base.edit(
            self._qualify_key(key),
            base_snapshot,
            editor,
            request=request,
            origin_parent_id=origin_parent_id,
            scope_override=self._resolve_scope_override(base_snapshot, scope_override),
            slot=self._role_map.get(slot, slot),
            label=label,
            config_override=self._phase_config(config_override),
            extra_inputs=self._phase_extra(extra_inputs),
        )

    @event_operation
    def submit_edit(
        self,
        key,
        base_snapshot,
        editor,
        *,
        request,
        origin_parent_id=None,
        scope_override=None,
        slot="optimize",
        label=None,
        config_override=None,
        extra_inputs=None,
        settle_cancelled=False,
    ):
        """Queue a stage-scoped EditOperator call enforcing narrowed ScopeSpec."""
        return self._base.submit_edit(
            self._qualify_key(key),
            base_snapshot,
            editor,
            request=request,
            origin_parent_id=origin_parent_id,
            scope_override=self._resolve_scope_override(base_snapshot, scope_override),
            slot=self._role_map.get(slot, slot),
            label=label,
            config_override=self._phase_config(config_override),
            extra_inputs=self._phase_extra(extra_inputs),
            settle_cancelled=settle_cancelled,
        )

    @event_operation
    def rollout(self, key, snapshot_id, **kwargs):
        """Run a stage-namespaced Train rollout and capture last_rollout_report."""
        if kwargs.get("attempt") is not None:
            kwargs = dict(kwargs, attempt=self._qualify_attempt(kwargs["attempt"]))
        batch = self._base.rollout(self._qualify_key(key), snapshot_id, **kwargs)
        self.last_rollout_report = batch.report
        return batch

    def _qualify_op_key(self, key: str) -> str:
        return self._qualify_key(key)

    def _op_spec_steps(self, spec):
        from .primitives import _is_edit_op_spec, infer_role, run_compute_steps, run_edit_steps

        q_key = self._qualify_key(spec.key)
        cfg_override = self._phase_config(spec.config_override)
        if _is_edit_op_spec(spec):
            slot = spec.slot or "optimize"
            mapped_slot = self._role_map.get(slot, slot)
            scope_override = self._resolve_scope_override(spec.base_snapshot_id, None)
            return (
                yield from run_edit_steps(
                    self._kernel,
                    q_key,
                    spec.base_snapshot_id,
                    spec.operator,
                    request=spec.request,
                    origin_parent_id=spec.origin_parent_id,
                    scope_override=scope_override,
                    slot=mapped_slot,
                    label=spec.label,
                    config_override=cfg_override,
                    extra_inputs=spec.extra_inputs,
                )
            )
        mapped_slot = self._role_map.get(spec.slot, spec.slot) if spec.slot else None
        eff_role = infer_role(spec.operator, role=spec.role, slot=spec.slot)
        result = yield from run_compute_steps(
            self._kernel,
            q_key,
            spec.operator,
            request=spec.request,
            target_snapshot_id=spec.target_snapshot_id,
            slot=mapped_slot,
            role=eff_role,
            label=spec.label,
            config_override=cfg_override,
        )
        if eff_role == "diagnose":
            self.last_diagnosis = result
        elif eff_role == "filter" and isinstance(result, Decision) and not result.accepted:
            self.filter_reject_count += 1
        elif eff_role == "gate" and isinstance(result, Decision) and not result.accepted:
            self.gate_reject_count += 1
        return result

    @event_operation
    def retain(self, key, snapshot_id, *, parents, kind="promoted", evidence_ids=(), reason=""):
        """Promote a stage candidate in RunState and update stage promotion counters."""
        q_key = self._qualify_key(key)
        record = self._base.retain(
            q_key,
            snapshot_id,
            parents=parents,
            kind=kind,
            evidence_ids=evidence_ids,
            reason=reason,
        )
        if q_key not in self._observed_retains:
            self._observed_retains.add(q_key)
            self.promoted_count += 1
            self.stall_rounds = 0
            self._retain_counted_step = True
        return record

    @event_operation
    def map_ops(self, key, specs, *, max_concurrency=None):
        """Dispatch a stage-namespaced wave of OpSpec calls through ScopedRuntime."""
        from .primitives import run_map_ops

        return run_map_ops(self, self._qualify_key(key), specs, max_concurrency=max_concurrency)

    @event_operation
    def select_final_on_val(self, key, *, root, candidates, top_k=None, direction=None):
        """Evaluate missing Val scores and select best candidate under stage namespace."""
        return self._base.select_final_on_val(
            self._qualify_key(key),
            root=root,
            candidates=candidates,
            top_k=top_k,
            direction=direction,
        )

    def terminal(self, attempt):
        q_att = self._qualify_attempt(attempt)
        event = self._base.terminal(q_att)
        if event is not None:
            self._observe_terminal(q_att, event["status"])
        return event

    def started(self, attempt):
        return self._base.started(self._qualify_attempt(attempt))

    def start(self, attempt, *, parent=None):
        return self._base.start(self._qualify_attempt(attempt), parent=parent)

    def parent(self, attempt):
        return self._base.parent(self._qualify_attempt(attempt))

    def register_parent(self, attempt, parent):
        return self._base.register_parent(self._qualify_attempt(attempt), parent)

    def stop_reason(self):
        global_stop = self._base.stop_reason()
        if global_stop:
            return global_stop
        if self._early_stop_stall is not None and self.stall_rounds >= self._early_stop_stall:
            return "stage_stall"
        return None

    def context(self, attempt):
        base_ctx = self._base.context(self._qualify_attempt(attempt))
        extra_inputs = dict(
            base_ctx.inputs,
            composite_phase=self.phase,
            composite_stage=self.stage_id,
            composite_cycle=self.cycle_index,
        )
        if self._coevolution_handoff:
            extra_inputs["coevolution_handoff"] = dict(self._coevolution_handoff)
        return replace(base_ctx, inputs=extra_inputs)

    def selection_versions(self, attempt, ids):
        return self._base.selection_versions(self._qualify_attempt(attempt), ids)

    def rollout_input(self, attempt, parent, ctx, *, key=None):
        q_key = self._qualify_key(key) if key is not None else None
        return self._base.rollout_input(self._qualify_attempt(attempt), parent, ctx, key=q_key)

    def record_candidate(
        self,
        attempt,
        parent,
        mutation,
        report,
        *,
        additional_sources=(),
        reference_evaluations=(),
    ):
        return self._base.record_candidate(
            self._qualify_attempt(attempt),
            parent,
            mutation,
            report,
            additional_sources=(self._qualify_attempt(source) for source in additional_sources),
            reference_evaluations=(self._qualify_key(key) for key in reference_evaluations),
        )

    def gate_reports(self, attempt, parent, candidate, **kwargs):
        qualified = self._qualify_attempt(attempt)
        if kwargs.get("parent_report") is None:
            kwargs["parent_report"] = self._prior_validation(f"{qualified}:parent-val", parent)
        return self._base.gate_reports(qualified, parent, candidate, **kwargs)

    def conclude_gate(self, attempt, parent, candidate, decision, reports, *, accept, admission=False):
        q_att = self._qualify_attempt(attempt)
        res = self._base.conclude_gate(q_att, parent, candidate, decision, reports, accept=accept, admission=admission)
        self._observe_terminal(q_att, ("admitted" if admission else "promoted") if accept else "rejected_gate")
        return res

    def finish_attempt(self, attempt, status, reason, **fields):
        q_att = self._qualify_attempt(attempt)
        res = self._base.finish_attempt(q_att, status, reason, **fields)
        self._observe_terminal(q_att, status)
        return res

    def retain_update(self, attempt, parent, candidate, reason, *, reports=(), decision=None):
        q_att = self._qualify_attempt(attempt)
        res = self._base.retain_update(q_att, parent, candidate, reason, reports=reports, decision=decision)
        self._observe_terminal(q_att, "updated")
        return res

    def fail(self, attempt, reason, *, stage=None):
        q_att = self._qualify_attempt(attempt)
        if stage is None:
            self._base.fail(q_att, reason)
        else:
            self._base.fail(q_att, reason, stage=stage)
        self._observe_terminal(q_att, "failed")

    def load_state(self, key):
        return self._base.load_state(f"{self._prefix}:{key}")

    def save_state(self, *, key, value):
        return self._base.save_state(key=f"{self._prefix}:{key}", value=value)

    def record(self, key, value):
        return self._base.record(self._qualify_key(key), value)

    def load_record(self, key):
        return self._base.load_record(self._qualify_key(key))

    def result(self, key):
        return self._base.result(self._qualify_key(key))

    def artifact(self, call_key, name, **options):
        return self._base.artifact(self._qualify_key(call_key), name, **options)

    def checkpoint_artifact(self, call_key, name, **options):
        return self._base.checkpoint_artifact(self._qualify_key(call_key), name, **options)

    def file_access(self, path):
        return self._scope_guard.resolve(path)

    def rng(self, step_key):
        return self._base.rng(self._qualify_key(step_key))

    def record_result(self, attempt, stage, result):
        return self._base.record_result(self._qualify_attempt(attempt), stage, result)

    def inherit(self, attempt, source, stages):
        return self._base.inherit(self._qualify_attempt(attempt), self._qualify_attempt(source), stages)

    def record_train_candidate(self, attempt, parent, candidate, report, baseline):
        return self._base.record_train_candidate(
            self._qualify_attempt(attempt), parent, candidate, report, baseline
        )

    def evaluation_report(self, key):
        if key == "baseline":
            return self._base.evaluation_report("baseline")
        q_key = self._qualify_key(key)
        try:
            return self._base.evaluation_report(q_key)
        except (KeyError, ValueError):
            return self._base.evaluation_report(key)

    def evaluate_many(self, requests, *, parallelism):
        qualified = []
        for req in requests:
            item = dict(req)
            if "evaluation_id" in item:
                item["evaluation_id"] = self._qualify_key(item["evaluation_id"])
            if item.get("attempt") is not None:
                item["attempt"] = self._qualify_attempt(item["attempt"])
            qualified.append(item)
        return self._base.evaluate_many(qualified, parallelism=parallelism)

    def conclude_group_gate(self, attempt, parent, candidate, decision, reports, *, accept, group_tasks):
        q_att = self._qualify_attempt(attempt)
        res = self._base.conclude_group_gate(
            q_att, parent, candidate, decision, reports, accept=accept, group_tasks=group_tasks
        )
        self._observe_terminal(q_att, "promoted" if accept else "rejected_gate")
        return res

    def commit_evolution_round(self, round_id, entries, *, attempts, selected):
        q_attempts = [self._qualify_attempt(att) for att in attempts]
        q_entries = [dict(row, attempt=self._qualify_attempt(row["attempt"])) for row in entries]
        return self._base.commit_evolution_round(
            f"{self._prefix}:{round_id}",
            q_entries,
            attempts=q_attempts,
            selected=selected,
        )

    @staticmethod
    def commit_round(method, index, state, snapshots, *, baseline="baseline"):
        return None

    @staticmethod
    def import_round(method, *, rescore=None):
        return 0, None

    def view(self, snapshot_id):
        return self._kernel.snapshots.view(self._base.snapshot(snapshot_id), self._scope_guard)

    def select_handoff_version(self, versions: list[str]) -> str:
        if not versions:
            raise ValueError("Stage versions cannot be empty")
        if self.config["primary_metric"] is not None:
            report = self._base.evaluation_report("baseline")
            direction = report["conditions"]["metrics"][self.config["primary_metric"]]["direction"]
            sign = -1 if direction == "maximize" else 1
            scored = [v for v in self._base.versions(versions) if v.val_score is not None]
            if scored:
                return min(
                    scored,
                    key=lambda v: (sign * v.val_score, -v.accepted_order, v.snapshot_id),
                ).snapshot_id
        return versions[-1]

    def finish(self, reason, versions):
        selected = self.select_handoff_version(versions) if versions else None
        return self.finish_selected(reason, versions, selected)

    def finish_selected(self, reason, versions, selected, *, selected_evaluation=None, **fields):
        if "selected_search" in fields:
            raise ValueError("Search selection requires a top-level Orchestrator")
        if selected_evaluation is not None:
            if selected not in versions:
                raise ValueError("Final selection must belong to the output versions")
            from corsi.kernel.evaluation.evaluation_records import EvaluationRecorder

            resolved_eval = (
                selected_evaluation
                if EvaluationRecorder(self._kernel.archive).load(selected_evaluation)
                else self._evaluation_key(selected_evaluation, selected)
            )
            fields["selected_evaluation"] = _selection_evidence(
                self._base, self._kernel, selected, resolved_eval
            )
        return dict(
            status="stage_finished",
            reason=reason,
            versions=list(versions),
            selected_version=selected,
            stage_id=self.stage_id,
            cycle=self.cycle_index,
            phase=self.phase,
            executed_attempts=self.executed_attempts,
            promoted_count=self.promoted_count,
            stall_rounds=self.stall_rounds,
            filter_reject_count=self.filter_reject_count,
            gate_reject_count=self.gate_reject_count,
            qualified_attempts=list(self.qualified_attempts),
            **fields,
        )

    @staticmethod
    def commit_candidate_decision(*args, **kwargs):
        raise ValueError("Candidate decisions require a top-level Orchestrator")

    @staticmethod
    def finish_candidate_search(*args, **kwargs):
        raise ValueError("Candidate search requires a top-level Orchestrator")

    def __getattr__(self, name):
        return getattr(self._base, name)


def _selection_evidence(runtime, kernel, selected, evaluation_id):
    from .lifecycle import _selection_evidence as _select_ev

    return _select_ev(runtime, kernel, selected, evaluation_id)
