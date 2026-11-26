# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Managed execution, durable facts and POSIX ownership for evolution."""

import copy
import dataclasses
import hashlib
import importlib.util
import inspect
import json
import math
import shutil
import time
from pathlib import Path

from filelock import lock_descriptor

from corsi.compatibility import keyword_aliases
from corsi.contracts.models import (
    CachedRollout,
    ScopeSpec,
    Stage,
    VersionSummary,
)
from corsi.contracts.validation import (
    InvalidEvaluationResult,
    InvalidOperatorOutput,
    validate_optimize_result,
)
from corsi.kernel.execution.supervisor import (
    ExecutionFailed,
    ExecutionUncertain,
    ProcessExecutor,
    decode,
    encode,
)
from corsi.kernel.execution.worker_model import collect_usage
from corsi.kernel.state.journal import Journal
from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder
from corsi.substrate.evaluation.evaluator import Evaluator, operator_feedback
from corsi.substrate.metering.llm_meter import BudgetExhausted, UsageMeter, UsageRecorder
from corsi.substrate.storage._archive_storage import artifact_digest
from corsi.substrate.storage.change_summary import conditions_id
from corsi.substrate.storage.run_events import event_operation, for_archive
from corsi.substrate.storage.scope_guard import ScopeGuard
from corsi.substrate.storage.snapshot_store import CandidateDirectory, ScopeViolation
from corsi.substrate.telemetry.runtime_logging import emit, logged_run

from .scheduling import ExecutionRequest


def operator_class(spec):
    cls = importlib.import_module(spec["module"])
    for name in spec["name"].split("."):
        cls = getattr(cls, name)
    return cls


def implementation(spec, method):
    if method == "grade":
        from corsi.compatibility import require_active_benchmark

        require_active_benchmark(spec)
    cls = operator_class(spec)
    if "runtime" in spec:
        inspect.signature(cls.from_runtime).bind(spec.get("config", {}), spec["runtime"])
    else:
        inspect.signature(cls).bind(**spec.get("config", {}))
    if not callable(getattr(cls, method, None)):
        raise ValueError(f"Missing implementation method: {method}")
    if type(spec.get("retry_safe", False)) is not bool:
        raise ValueError("retry_safe must be a boolean")
    return dict(spec)


@keyword_aliases(surface="scope")
class Kernel:
    def __init__(
        self,
        archive,
        snapshots,
        operators,
        target,
        benchmark,
        tasks,
        *,
        scope: ScopeSpec,
        implementation_id: str,
        max_attempts=1,
        candidate_train=False,
        orchestrator=None,
        batch=None,
        population=None,
        ace=None,
        ahe=None,
        max_retries=2,
        concurrency=None,
        events=None,
        stage_timeout=60,
        stage_overrides=None,
        total_timeout=None,
        evaluation_options=None,
        meter=None,
        model=None,
        experience=None,
        primary_metric=None,
        run_seed=0,
        pairwise=None,
        cancelled=lambda: False,
        checkpoint=lambda _: None,
        validate_candidate=None,
    ):
        from corsi.compatibility import reference

        operators = {k: reference(v) for k, v in operators.items()}
        from corsi.orchestration.assembly import operator_slots
        from library.orchestrators import legacy_flow

        if orchestrator is not None and any(v is not None for v in (batch, population, ace, ahe)):
            raise ValueError("Cannot combine orchestrator with legacy algorithm arguments")
        flow = (
            orchestrator
            if orchestrator is not None
            else legacy_flow(batch=batch, population=population, ace=ace, ahe=ahe)
        )
        configurable, fixed = operator_slots(flow["use"])
        required_roles = (set(configurable) & {stage.value for stage in Stage}) | set(fixed)
        if set(operators) != required_roles:
            raise ValueError(f"{flow['use']} requires operator bindings {sorted(required_roles)}")
        if fixed:
            from corsi.kernel.registry import builtin_registry

            for stage, binding in fixed.items():
                entry = builtin_registry().resolve(stage, binding["use"])
                if (operators[stage]["module"], operators[stage]["name"]) != (
                    entry.module,
                    entry.implementation,
                ):
                    raise ValueError(f"orchestrator.operators.{stage} implementation is fixed")
        if not implementation_id or type(max_attempts) is not int or max_attempts < 0:
            raise ValueError("Invalid run identity or attempt limit")
        if type(max_retries) is not int or max_retries < 0:
            raise ValueError("Invalid recovery limit")
        from corsi.substrate.configuration import stage_overrides as normalize_overrides

        overrides = normalize_overrides(
            {} if stage_overrides is None else stage_overrides, stage_timeout
        )
        if total_timeout is not None and (not math.isfinite(total_timeout) or total_timeout <= 0):
            raise ValueError("Invalid run timeout")
        if type(run_seed) is not int:
            raise ValueError("run_seed must be an integer")
        if type(candidate_train) is not bool:
            raise ValueError("candidate_train must be a boolean")
        if (model is not None or (experience and experience.get("model"))) and meter is None:
            meter = UsageMeter(archive.run_id, UsageRecorder(archive))
        self.model = copy.deepcopy(model)
        self.experience = copy.deepcopy(experience)
        operators, target, benchmark, tasks = copy.deepcopy((operators, target, benchmark, tasks))
        self.archive, self.snapshots, self.operators = archive, snapshots, operators
        self.target, self.benchmark, self.tasks = target, benchmark, tasks
        self.scope = ScopeGuard(scope)
        self.validate_candidate = validate_candidate
        self.meter, self.cancelled, self.checkpoint = meter, cancelled, checkpoint
        if events is not None and events.archive is not archive:
            raise ValueError("Event service belongs to another Archive")
        self.events = events if events is not None else for_archive(archive)
        self.journal = Journal(archive)
        self.executor = ProcessExecutor(archive.directory / "executions", events=self.events)
        self.config = dict(
            implementation_id=implementation_id,
            primary_metric=primary_metric,
            run_seed=run_seed,
            model=None
            if model is None
            else dict(model, client=implementation(model["client"], "invoke")),
            operators={
                k: implementation(
                    v,
                    dict(
                        select="select",
                        rollout="plan_rollout",
                        diagnose="diagnose",
                        optimize="optimize",
                        filter="check",
                        gate="decide",
                    )[k],
                )
                for k, v in operators.items()
            },
            target=implementation(target, "execute"),
            benchmark=implementation(benchmark, "grade"),
            tasks=encode(tasks),
            scope=dataclasses.asdict(scope),
            max_attempts=max_attempts,
            max_retries=max_retries,
            stage_timeout=stage_timeout,
            total_timeout=total_timeout,
            evaluation_options=encode(evaluation_options or {}),
            budget=None
            if meter is None
            else dict(
                token_limit=meter.token_limit,
                cost_limit=str(meter.cost_limit) if meter.cost_limit is not None else None,
                currency=meter.currency,
                cost_basis=meter.cost_basis,
                price_file=str(meter.prices.path),
                cost_limit_ignored_reason=meter.cost_limit_ignored_reason,
            ),
        )
        if overrides:
            self.config["stage_overrides"] = overrides
        if candidate_train:
            self.config["candidate_train"] = True
        from corsi.orchestration.configuration import prepare

        orchestration = prepare(
            flow=flow,
            operators=operators,
            tasks=tasks,
            model=model,
            evaluation_options=evaluation_options,
            implementation=implementation,
        )
        self.orchestrator = orchestration.binding
        self.config.update(orchestration.identity)
        if fixed:
            self.config["fixed_operator_stages"] = sorted(fixed)
        self.per_task_scores = orchestration.per_task_scores
        if meter is not None and meter.run_id != archive.run_id:
            raise ValueError("Meter belongs to another run")
        if self.experience is not None:
            self.experience["operator"] = implementation(self.experience["operator"], "summarize")
            self.config["experience"] = self.experience
        if pairwise is not None:
            # Optional pairwise port: Gate gets decide_paired when it implements it, else decide.
            if "gate" not in operators:
                raise ValueError("Pairwise evaluation requires a bound Gate")
            gate_cls = operator_class(operators["gate"])
            self.config["pairwise"] = dict(
                evaluator=implementation(copy.deepcopy(pairwise), "compare"),
                gate_method="decide_paired"
                if callable(getattr(gate_cls, "decide_paired", None))
                else "decide",
            )
        concurrency = {} if concurrency is None else concurrency
        from corsi.substrate.configuration import concurrency_options

        concurrency = concurrency_options(concurrency)
        if concurrency != dict(max_operator_calls=1, max_active_workers=1):
            self.config["concurrency"] = concurrency
        from .scheduling import Coordinator

        saved_run = self.journal.get("run")
        self.runtime_schema_version = (
            1 if saved_run is None else saved_run["config"].get("runtime_schema_version", 0)
        )
        if self.runtime_schema_version:
            self.config["runtime_schema_version"] = self.runtime_schema_version
        if saved_run is not None and "concurrency" in saved_run["config"]:
            previous = saved_run["config"]["concurrency"]
            if concurrency_options(previous) == concurrency:
                self.config["concurrency"] = previous
        self.coordinator = Coordinator(self, **concurrency)
        self.executor.coordinator = self.coordinator
        if self.runtime_schema_version:
            self.executor.run_id = archive.run_id
        self.deadline = None
        self.active_stage = "select"

    def close(self):
        self.events.close()

    def _stop(self):
        if self.cancelled():
            return "cancelled"
        if self.deadline is not None and time.time() >= self.deadline:
            return "deadline"
        if self.meter is not None:
            try:
                self.meter.check_budget()
            except BudgetExhausted:
                return "budget_exhausted"
        return None

    @event_operation
    def _stage(self, *args, **kwargs):
        return self.coordinator.run_calls([lambda: self._stage_steps(*args, **kwargs)])[0]

    def _stage_steps(
        self, attempt, stage, args, validate, *, parent=None, call_key=None, role=None
    ):
        self.active_stage = stage
        role = role or stage
        key = call_key or f"{attempt}:{stage}"
        committed = self.journal.get(key)
        if committed is not None:
            emit("stage_reused", attempt_id=attempt, stage=stage)
            self._record_stage(attempt, stage, decode(committed["value"]), call_key=key, role=role)
            if stage == "optimize":
                for ordinal in range(self.config["max_retries"] + 1):
                    started = self.journal.get(f"{key}:start:{ordinal}")
                    if started is not None and started["workspace"]:
                        path = Path(started["workspace"]["path"])
                        if path.exists():
                            self.executor.recover(started["execution_id"])
                            shutil.rmtree(path)
            return decode(committed["value"])
        emit("stage_started", attempt_id=attempt, stage=stage, call_id=key)
        probe_service = None
        history_service = None
        if stage == "diagnose" and self.operators[role].get("config", {}).get(
            "history_enabled", False
        ):
            from corsi.kernel.state.history import HistoryService

            binding = self.operators[role]
            diagnoser = operator_class(binding)
            proposal_only = getattr(diagnoser, "comparable_train_history", False)
            if proposal_only or not getattr(diagnoser, "train_only_context", False):
                paths = binding["config"]["optimization_object"]["paths"] if proposal_only else None
                history_service = HistoryService(
                    self,
                    parent_id=parent.snapshot_id,
                    proposal_paths=paths,
                    experiences=args[-1].experiences,
                    config=binding["config"],
                )
        effective_timeout = (
            self.config.get("stage_overrides", {})
            .get(stage, {})
            .get("timeout", self.config["stage_timeout"])
        )
        timing = self.journal.get(f"{key}:deadline")
        if timing is None:
            previous = self.journal.get(f"{key}:start:0")
            started_at = time.time() if previous is None else previous.get("started_at")
            if (
                type(started_at) not in (int, float)
                or not math.isfinite(started_at)
                or started_at <= 0
            ):
                # A completed, terminated result can still be committed; only
                # new dispatch requires recoverable timing evidence.
                started_at = None
            timing = (
                None
                if started_at is None
                else self.journal.put(
                    f"{key}:deadline",
                    dict(
                        started_at=started_at,
                        effective_timeout=effective_timeout,
                        deadline=min(
                            started_at + effective_timeout,
                            self.deadline if self.deadline is not None else math.inf,
                        ),
                    ),
                )
            )
        stage_deadline = timing["deadline"] if timing is not None else None
        if stage == "filter":
            from corsi.kernel.evaluation.probe import ProbeService

            probe_service = ProbeService(
                self, attempt, args[0].snapshot_id, args[1].snapshot_id, stage_deadline
            )
        for ordinal in range(self.config["max_retries"] + 1):
            execution_id = f"{self.archive.run_id}:{key}:{ordinal}"
            start_key = f"{key}:start:{ordinal}"
            started = self.journal.get(start_key)
            workspace = None
            fresh = started is None
            if fresh:
                if stage_deadline is None:
                    raise ExecutionUncertain("Stage start time cannot be established")
                if time.time() >= stage_deadline:
                    raise ExecutionFailed(
                        dict(status="timeout", reason="Stage deadline reached", retryable=False)
                    )
                stop = self._stop()
                if stop:
                    raise BudgetExhausted(stop)
                if stage == "optimize":
                    path = (
                        self.archive.directory
                        / "workspaces"
                        / hashlib.sha256(execution_id.encode()).hexdigest()
                    )
                    path.parent.mkdir(exist_ok=True)
                    if path.exists():
                        shutil.rmtree(path)
                    with self.snapshots.edit(parent, self.scope) as source:
                        shutil.copytree(source.path, path)
                    workspace = dict(
                        path=str(path), parent_id=parent.snapshot_id, scope=self.config["scope"]
                    )
                    if self.operators[role].get("workspace") is not None:
                        workspace["policy"] = self.operators[role]["workspace"]
                started = self.journal.put(
                    start_key,
                    dict(
                        execution_id=execution_id,
                        ordinal=ordinal,
                        started_at=time.time(),
                        args=encode(args),
                        workspace=workspace,
                    ),
                )
                self.checkpoint(f"{stage}:started")
            else:
                workspace = started["workspace"]
            recovered = None if fresh else self.executor.recover(execution_id)
            if not fresh and recovered is None:
                result = dict(
                    execution_id=execution_id,
                    status="failed",
                    reason="Launch was not confirmed",
                    retryable=True,
                )
            else:
                result = (
                    recovered
                    if recovered is not None
                    else (
                        yield ExecutionRequest(
                            (
                                execution_id,
                                self.operators[role],
                                self._gate_method(stage, role)
                                or {
                                    "select": "select",
                                    "rollout": "plan_rollout",
                                    "diagnose": "diagnose",
                                    "optimize": "optimize",
                                    "filter": "check",
                                    "gate": "decide",
                                }[stage],
                                decode(started["args"]),
                            ),
                            dict(
                                timeout=effective_timeout,
                                deadline=stage_deadline,
                                event_context=(
                                    dict(
                                        run_id=self.archive.run_id,
                                        call_id=key,
                                        attempt_id=attempt,
                                        execution_id=execution_id,
                                        trace_id=hashlib.sha256(
                                            self.archive.run_id.encode()
                                        ).hexdigest()[:32],
                                        span_id=hashlib.sha256(execution_id.encode()).hexdigest()[
                                            :16
                                        ],
                                        parent_span_id=hashlib.sha256(
                                            key.encode()
                                        ).hexdigest()[:16],
                                    )
                                    if self.runtime_schema_version
                                    else None
                                ),
                                probe_service=probe_service,
                                **(
                                    {"history_service": history_service}
                                    if history_service is not None
                                    else {}
                                ),
                                workspace=workspace,
                                model=self._model_configuration(
                                    attempt, stage, parent, execution_id
                                ),
                                cancelled=self.cancelled,
                            ),
                        )
                    )
                )
            collect_usage(self.executor, self.archive, self.meter)
            execution_path = (
                self.executor.directory / hashlib.sha256(execution_id.encode()).hexdigest()
            )
            artifacts = [
                dict(
                    path=path.relative_to(self.archive.directory).as_posix(),
                    sha256=artifact_digest(
                        self.archive.directory, path.relative_to(self.archive.directory).as_posix()
                    ),
                )
                for path in sorted((execution_path / "artifacts").glob("*.json"))
            ]
            if artifacts:
                self.journal.event(
                    f"{key}:artifacts:{ordinal}",
                    "runtime_recorded",
                    artifacts=artifacts,
                    metadata=dict(execution_id=execution_id),
                )
            saved_result = self.journal.get(f"{key}:execution:{ordinal}")
            if saved_result is not None:
                result = saved_result
            self.journal.put(f"{key}:execution:{ordinal}", result)
            self.checkpoint(f"{stage}:result")
            if result["status"] != "completed":
                if workspace and workspace.get("policy") and Path(workspace["path"]).exists():
                    shutil.rmtree(workspace["path"])
                if stage_deadline is None:
                    raise ExecutionUncertain("Stage start time cannot be established")
                if result.get("budget_exhausted"):
                    raise BudgetExhausted("budget_exhausted")
                if result.get("fatal"):
                    raise RuntimeError(result["reason"])
                if result.get("cancelled") or self._stop():
                    raise BudgetExhausted(self._stop() or "cancelled")
                if (
                    result.get("retryable")
                    and self._can_retry_stage(role)
                    and result.get("status") != "timeout"
                    and result.get("reason") != "timeout"
                    and time.time() < stage_deadline
                    and ordinal < self.config["max_retries"]
                ):
                    recovery_key = f"{key}:recovery:{ordinal}"
                    if (
                        self.journal.get(recovery_key) is None
                        and self.journal.get(f"{key}:start:{ordinal + 1}") is None
                    ):
                        self.journal.put(
                            recovery_key,
                            dict(
                                previous_execution_id=execution_id,
                                next_ordinal=ordinal + 1,
                                reason=result.get("reason"),
                                decided_at=time.time(),
                            ),
                        )
                    emit(
                        "stage_retry",
                        attempt_id=attempt,
                        stage=stage,
                        execution_id=execution_id,
                        ordinal=ordinal,
                        next_ordinal=ordinal + 1,
                        reason=result.get("reason"),
                    )
                    continue
                raise ExecutionFailed(result)
            try:
                value = decode(result["value"])
            except (ValueError, TypeError, KeyError) as exc:
                raise InvalidOperatorOutput(f"Invalid {stage} wire result: {exc}") from exc
            if stage == "optimize":
                path = Path(workspace["path"])
                try:
                    validate_optimize_result(value)
                    candidate = self.snapshots.create_candidate(
                        parent,
                        CandidateDirectory(path, parent.snapshot_id, self.scope),
                        validate=self._validate_candidate_resources
                        if self.validate_candidate
                        else None,
                    )
                except (InvalidOperatorOutput, ScopeViolation):
                    if workspace.get("policy"):
                        shutil.rmtree(path)
                    raise
                value = dict(
                    snapshot_id=candidate.snapshot.snapshot_id if candidate.snapshot else None,
                    diff=encode(candidate.diff),
                )
            else:
                value = validate(value)
            self.journal.put(key, dict(value=encode(value)))
            self.checkpoint(f"{stage}:saved")
            self._record_stage(attempt, stage, value, call_key=key, role=role)
            self.checkpoint(f"{stage}:committed")
            if workspace:
                shutil.rmtree(workspace["path"])
            return value
        raise AssertionError("Unreachable recovery state")

    def _can_retry_stage(self, role):
        binding = self.operators[role]
        if not binding.get("retry_safe", False):
            return False
        # Preserve the native method execution policy for external Worker calls.
        # A lost Worker receipt does not establish that the call can be issued again.
        if role in ("diagnose", "optimize") and self.model is not None:
            if getattr(operator_class(binding), "train_only_context", False):
                worker = operator_class(self.model["client"])
                return getattr(worker, "usage_protocol", None) != "corsi.external-agent.v1"
        return True

    def _validate_candidate_resources(self, files):
        try:
            self.validate_candidate(files)
        except ValueError as exc:
            raise InvalidOperatorOutput(f"Invalid candidate resources: {exc}") from exc

    def _gate_method(self, stage, role):
        """Formal Gate uses decide_paired only when a pairwise port is configured and implemented."""
        paired = self.config.get("pairwise")
        if stage == "gate" and role == "gate" and paired is not None:
            return paired["gate_method"]
        return None

    def _pairwise(self, attempt, parent_id, candidate_id, *, gates=None):
        """Run the optional pairwise evaluator once per attempt; the journal makes it idempotent.

        ``gates`` (the same Gate projections the Gate receives) lets the evaluator skip work when
        the Gate scores alone already decide the attempt."""
        key = f"{attempt}:pairwise"
        committed = self.journal.get(key)
        if committed is not None:
            return committed["report"]
        spec = self.config["pairwise"]["evaluator"]
        timeout = (
            decode(self.config["evaluation_options"]).get("grading_timeout")
            or self.config["stage_timeout"]
        )
        context = dict(
            run_id=self.archive.run_id,
            attempt_id=attempt,
            split="val",
            seed=self.config["run_seed"],
            **(gates or {}),
        )
        for ordinal in range(self.config["max_retries"] + 1):
            stop = self._stop()
            if stop:
                raise BudgetExhausted(stop)
            execution_id = f"{self.archive.run_id}:{key}:{ordinal}"
            result = self.executor.execute(
                execution_id,
                spec,
                "compare",
                [parent_id, candidate_id],
                kwargs=dict(context=context),
                timeout=timeout,
                deadline=self.deadline,
                cancelled=self.cancelled,
            ) or dict(status="failed", reason="Launch was not confirmed", retryable=True)
            if result["status"] != "completed":
                if result.get("budget_exhausted"):
                    raise BudgetExhausted("budget_exhausted")
                if result.get("fatal"):
                    raise RuntimeError(result["reason"])
                if result.get("cancelled") or self._stop():
                    raise BudgetExhausted(self._stop() or "cancelled")
                if result.get("retryable") and ordinal < self.config["max_retries"]:
                    continue
                raise ExecutionFailed(result)
            report = decode(result["value"])
            if not isinstance(report, dict) or not isinstance(report.get("outcome"), str):
                raise InvalidEvaluationResult("Pairwise report requires a string outcome")
            usage = report.get("token_usage")
            if usage is not None and (
                not isinstance(usage, dict) or not {"usage", "provider", "model"} <= set(usage)
            ):
                raise InvalidEvaluationResult(
                    "Pairwise token usage requires usage, provider and model"
                )
            if usage is not None and self.meter is not None:
                from corsi.substrate.metering.llm_meter import CallContext

                self.meter.record(
                    f"{key}:{ordinal}",
                    CallContext(
                        self.archive.run_id,
                        "grading_usage",
                        "gate",
                        attempt_id=attempt,
                        evaluation_id=key,
                        snapshot_id=candidate_id,
                    ),
                    usage["usage"],
                    provider=usage["provider"],
                    model=usage["model"],
                    granularity=usage.get("granularity", "detail"),
                    call_count=usage.get("call_count", 1),
                    scope_id=usage.get("scope_id"),
                    normalization=usage.get("normalization"),
                    complete=usage.get("complete", True) is True,
                    metering="external",
                )
            self.journal.put(
                key,
                dict(
                    parent=self._ref(parent_id),
                    candidate=self._ref(candidate_id),
                    execution_id=execution_id,
                    report=report,
                ),
            )
            emit("pairwise_committed", attempt_id=attempt, outcome=report["outcome"])
            return report
        raise AssertionError("Unreachable recovery state")

    def _record_stage(self, attempt, stage, value, *, call_key=None, role=None):
        key = call_key or f"{attempt}:{stage}"
        result = self.archive.get(f"runtime:{key}")
        fields = dict(status="completed")
        if key != f"{attempt}:{stage}" or role not in (None, stage):
            fields["metadata"] = dict(call_schema_version=1, step_id=key, role=role or stage)
        if stage in ("filter", "gate"):
            fields.update(status="accepted" if value.accepted else "rejected", reason=value.reason)
        self.journal.event(
            f"{key}:stage-result",
            "stage_result",
            attempt_id=attempt,
            stage=stage,
            artifacts=result["event"]["artifacts"],
            **fields,
        )
        emit("stage_committed", attempt_id=attempt, stage=stage)

    def _evaluate(
        self, evaluation_id, snapshot_id, split, attempt=None, task_ids=None, **options,
    ):
        request = dict(evaluation_id=evaluation_id, snapshot_id=snapshot_id, split=split,
                       attempt=attempt, task_ids=task_ids, **options)
        limit = options.get('parallelism') or decode(self.config['evaluation_options']).get('parallelism', 1)
        return self._drive_evaluations([request], limit)[0]

    def _evaluate_many(self, requests, *, parallelism):
        """Share one Coordinator limit across independently archived evaluations.

        Requests retain their evaluation IDs, deadlines and item recovery keys.
        Reports preserve input order. Duplicate IDs fail before any dispatch.
        """
        requests = [dict(request, parallelism=parallelism) for request in requests]
        ids = [request['evaluation_id'] for request in requests]
        if len(ids) != len(set(ids)):
            raise ValueError('Evaluation batch IDs must be unique')
        if (type(parallelism) is not int or parallelism < 1
                or parallelism > min(self.coordinator.call_limit, self.coordinator.execution_limit)):
            raise ValueError('Shared rollout parallelism exceeds managed capacity')
        return self._drive_evaluations(requests, parallelism)

    def _drive_evaluations(self, requests, limit):
        from corsi.kernel.evaluation.managed import plan_dispatch
        assignments = plan_dispatch(self,requests) if requests else None
        if assignments is None:
            return self._drive_evaluation_wave([{k:v for k,v in r.items() if k != "dispatch_group"} for r in requests],limit)
        groups, reports = {}, [None] * len(requests)
        for index,(request,hint) in enumerate(zip(requests,assignments,strict=True)):
            row = {k:v for k,v in request.items() if k != "dispatch_group"}
            row["evaluation_dispatch"] = hint
            groups.setdefault((hint["wave"],hint["phase"]),[]).append((index,row))
        for key in sorted(groups):
            group = groups[key]
            result = self._drive_evaluation_wave([r for _,r in group],limit)
            for (index,_),report in zip(group,result,strict=True): reports[index] = report
        return reports

    def _drive_evaluation_wave(self, requests, limit):
        from corsi.substrate.storage.run_events import event_context
        reports, pending, factories, contexts, generators = [None] * len(requests), [], [], [], []
        shared_stop = [False]
        try:
            for index, request in enumerate(requests):
                steps = self._evaluation_steps(**request, _shared_stop=shared_stop)
                generators.append(steps)
                try:
                    batch = next(steps)
                except StopIteration as completed:
                    reports[index] = completed.value
                    continue
                pending.append((index, steps, len(batch)))
                factories.extend(batch)
                contexts.extend(dict(event_context.get()) for _ in batch)
            # Flatten work, not reports: candidate tails can fill each other's
            # slots without nesting coordinators or creating scheduler threads.
            items = self.coordinator.run_calls(factories, limit=limit, contexts=contexts) if factories else []
            offset = 0
            for index, steps, count in pending:
                try:
                    steps.send(items[offset:offset+count])
                except StopIteration as completed:
                    reports[index] = completed.value
                else:
                    raise RuntimeError('Evaluation yielded more than one item batch')
                offset += count
            return reports
        finally:
            for steps in generators:
                steps.close()

    def _evaluation_steps(
        self, evaluation_id, snapshot_id, split, attempt=None, task_ids=None, *,
        invocation=None, deadline=None, tasks_override=None, parallelism=None, _shared_stop=None,
        evaluation_dispatch=None,
    ):
        from corsi.checkpoint.state import report_for
        from corsi.kernel.evaluation.managed import ManagedEvaluation

        key = "manual-evaluation:" + hashlib.sha256(evaluation_id.encode()).hexdigest()
        if invocation is None and self.journal.get(key) is not None:
            raise ValueError("Evaluation ID belongs to an explicit evaluation")
        cancelled = lambda: self.cancelled() or bool(_shared_stop and _shared_stop[0])
        benchmark = self.benchmark
        if evaluation_dispatch is not None:
            if "runtime" not in benchmark:
                raise ValueError("Batch assignment requires a runtime-aware Benchmark")
            benchmark = dict(benchmark,runtime=dict(benchmark["runtime"],evaluation_dispatch=evaluation_dispatch))
        calls = ManagedEvaluation(self.executor, self.target, benchmark, cancelled)
        def parallel_items(factories, *, limit):
            from corsi.substrate.storage.run_events import event_context
            context = dict(event_context.get())
            return self.coordinator.run_calls(factories, limit=limit,
                contexts=[context for _ in factories])
        evaluator = Evaluator(
            self.tasks if tasks_override is None else tasks_override,
            calls.target,
            calls.benchmark,
            EvaluationRecorder(self.archive, invocation=invocation),
            usage_meter=self.meter,
            call_runner=calls,
            parallel_runner=parallel_items,
        )
        if _shared_stop is not None:
            evaluator.halt_callback = lambda: _shared_stop.__setitem__(0, True)
        options = decode(self.config['evaluation_options'])
        if parallelism is not None:
            if (type(parallelism) is not int or parallelism < 1
                    or parallelism > min(self.coordinator.call_limit, self.coordinator.execution_limit)):
                raise ValueError('Rollout parallelism exceeds the managed call/worker capacity')
            options = dict(options, parallelism=parallelism)
        if invocation is None and tasks_override is None:
            inherited = report_for(
                self.archive, evaluator, options, evaluation_id, snapshot_id, split, task_ids,
            )
            if inherited is not None:
                return inherited
        report = yield from evaluator.iterate(
            run_id=self.archive.run_id,
            evaluation_id=evaluation_id,
            snapshot_id=snapshot_id,
            split=split,
            attempt_id=attempt,
            task_ids=task_ids,
            include_execution_inputs=tasks_override is not None,
            run_deadline=deadline if deadline is not None else self.deadline,
            cancelled=cancelled,
            **options,
        )
        if any(item.get("failure_kind") in ("configuration", "facility") for item in report["items"]) or any(
            call.get("fatal") for item in report["items"] for call in item["calls"]
        ):
            raise RuntimeError(f"Shared evaluation facility failed: {evaluation_id}")
        if attempt is not None and self._stop():
            raise BudgetExhausted(self._stop())
        return report

    def run(self, root):
        with (self.archive.directory / "run.lock").open("a+b") as lock:
            try:
                if not lock_descriptor(lock.fileno(), blocking=False):
                    raise BlockingIOError("Lock is held")
            except BlockingIOError:
                return dict(status="running", run_id=self.archive.run_id)
            return self._run_owned(root)

    @event_operation
    @logged_run
    def _run_owned(self, root, *, initialization=None):
        self.archive.reload()
        if self.journal.get("run:mode") == "frozen_evaluation":
            raise ValueError("Frozen evaluation cannot resume as evolution")
        identity = dict(config=self.config, root_id=root.snapshot_id)
        initialized = self.journal.get("run")
        if initialized is None:
            now = initialization["started_at"] if initialization is not None else time.time()
            initialized = self.journal.put(
                "run",
                dict(
                    identity,
                    started_at=now,
                    deadline=initialization["deadline"]
                    if initialization is not None
                    else (
                        now + self.config["total_timeout"] if self.config["total_timeout"] else None
                    ),
                ),
            )
        elif any(initialized[k] != json.loads(json.dumps(v)) for k, v in identity.items()):
            raise ValueError("Run configuration or implementation identity changed")
        self.deadline = initialized["deadline"]
        if self.meter is not None:
            self.meter.restore(UsageRecorder(self.archive).facts())
        from corsi.orchestration.runtime import OrchestrationRuntime

        runtime = OrchestrationRuntime(self)
        if not self.orchestrator.recover(runtime, root.snapshot_id):
            from corsi.kernel.state.experience import recover_history

            recover_history(self)
        final = self.journal.get("run:finished")
        if final is not None:
            emit("run_result_reused")
            return final
        self.executor.reconcile()
        collect_usage(self.executor, self.archive, self.meter)
        self.snapshots.save(root)
        return self.orchestrator.run(runtime, root.snapshot_id)

    @event_operation
    @logged_run
    def evaluate_frozen_owned(self, root, *, initialization):
        """One existing Evaluator invocation; no Worker or search loop."""
        self.archive.reload()
        if self.config["max_attempts"] != 0:
            raise ValueError("Frozen evaluation requires max_attempts=0")
        mode = self.journal.get("run:mode")
        if mode is None:
            if self.journal.get("run") is not None or self.journal.get("run:finished") is not None:
                raise ValueError("Evolution cannot resume as frozen evaluation")
            self.journal.put("run:mode", "frozen_evaluation")
        elif mode != "frozen_evaluation":
            raise ValueError("Run mode conflict")
        identity = dict(
            config=self.config,
            root_id=root.snapshot_id,
            started_at=initialization["started_at"],
            deadline=initialization["deadline"],
        )
        saved = self.journal.get("run")
        if saved is None:
            self.journal.put("run", identity)
        elif saved != json.loads(json.dumps(identity)):
            raise ValueError("Frozen evaluation identity changed")
        self.deadline = identity["deadline"]
        if self.meter is not None:
            self.meter.restore(UsageRecorder(self.archive).facts())
        self.executor.reconcile()
        collect_usage(self.executor, self.archive, self.meter)
        report = self._evaluate("frozen-test", root.snapshot_id, "test", invocation="manual")
        final = dict(
            status="stopped",
            run_id=self.archive.run_id,
            reason="evaluation_only" if report["complete"] else "evaluation_incomplete",
            attempts=[],
            versions=[root.snapshot_id],
            selected_version=root.snapshot_id,
            usage=self.meter.summary() if self.meter else None,
        )
        previous = self.journal.get("run:finished")
        if previous is not None:
            return previous
        return self.journal.put("run:finished", final)

    @event_operation
    @logged_run
    def evaluate_owned(self, snapshot_id, split, *, evaluation_id, initialization):
        """Evaluate an explicitly requested version while the caller owns run.lock."""
        from corsi.compatibility import SPLITS

        split = SPLITS.get(split, split)
        if split not in ("train", "val", "test"):
            raise ValueError("Unknown evaluation split")
        if not isinstance(evaluation_id, str) or not evaluation_id.strip():
            raise ValueError("Evaluation ID must be nonempty")
        if evaluation_id in ("baseline", "test-audit", "sealed-audit") or evaluation_id.startswith(
            "attempt-"
        ):
            raise ValueError("Evaluation ID is reserved for kernel evaluations")
        if not self.archive.query(kind="snapshot_recorded", snapshot=self._ref(snapshot_id)):
            raise ValueError("Snapshot is not recorded in this run")
        self.snapshots.load(snapshot_id)
        if not any(task.split == split for task in self.tasks):
            raise ValueError("No tasks in the requested split")
        final = self.journal.get("run:finished")
        if split == "test" and (final is None or snapshot_id not in final["versions"]):
            raise ValueError("Select a final eligible version after evolution finishes")
        key = "manual-evaluation:" + hashlib.sha256(evaluation_id.encode()).hexdigest()
        request = dict(evaluation_id=evaluation_id, snapshot_id=snapshot_id, split=split)
        previous = self.journal.get(key)
        if previous is not None and previous != request:
            raise ValueError("Evaluation identity conflict")
        if previous is None:
            token = hashlib.sha256(repr((self.archive.run_id, evaluation_id)).encode()).hexdigest()
            directory = self.archive.directory / "evaluations" / token
            if self.archive.evaluation(evaluation_id) is not None or (
                directory.exists() and any(directory.glob("*.json"))
            ):
                raise ValueError("Evaluation ID already belongs to another request")
            self.journal.put(key, request)
        recorder = EvaluationRecorder(self.archive, invocation="manual")
        facts = recorder.load(evaluation_id)
        if facts and facts[-1]["kind"] == "report":
            emit("evaluation_reused", evaluation_id=evaluation_id)
            return facts[-1]["report"]
        self.deadline = initialization["deadline"]
        if self.meter is not None:
            self.meter.restore(UsageRecorder(self.archive).facts())
        self.executor.reconcile()
        collect_usage(self.executor, self.archive, self.meter)
        stop = self._stop()
        if stop:
            return dict(status="not_started", reason=stop, evaluation_id=evaluation_id)
        return self._evaluate(evaluation_id, snapshot_id, split, invocation="manual")

    def audit(self, snapshot_id, *, evaluation_id="test-audit"):
        """Explicit final-version audit; never feeds reports to evolution operators."""
        with (self.archive.directory / "run.lock").open("a+b") as lock:
            try:
                if not lock_descriptor(lock.fileno(), blocking=False):
                    raise BlockingIOError("Lock is held")
            except BlockingIOError:
                return dict(status="running", run_id=self.archive.run_id)
            return self._audit_owned(snapshot_id, evaluation_id=evaluation_id)

    @event_operation
    @logged_run
    def _audit_owned(self, snapshot_id, *, evaluation_id="test-audit"):
        self.archive.reload()
        final = self.journal.get("run:finished")
        if final is None or snapshot_id not in final["versions"]:
            raise ValueError("Select a final eligible version after evolution finishes")
        initialized = self.journal.get("run")
        if initialized["config"] != json.loads(json.dumps(self.config)):
            raise ValueError("Run configuration or implementation identity changed")
        if self.meter is not None:
            self.meter.restore(UsageRecorder(self.archive).facts())
        # Test has its own evaluation timeout and shares model budgets,
        # but it does not spend time from the completed optimization.
        self.deadline = None
        try:
            stop = self._stop()
            if stop:
                return dict(status="not_started", reason=stop)
            return self._evaluate(evaluation_id, snapshot_id, "test")
        finally:
            self.deadline = initialized["deadline"]

    def _versions(self, versions):
        from corsi.kernel.evaluation.facts import task_scores

        metric = self.config["primary_metric"]
        results = []
        for order, snapshot_id in enumerate(versions):
            score = None
            if metric is not None:
                records = self.archive.query(purpose="val", snapshot=self._ref(snapshot_id))
                reports = [
                    r["event"]
                    for r in records
                    if r["event"].get("metadata", {}).get("complete")
                    and r["event"].get("metadata", {}).get("invocation") != "manual"
                ]
                if not reports or metric not in reports[-1]["metrics"]:
                    raise ValueError("Eligible version lacks a formal primary metric")
                score = reports[-1]["metrics"][metric]
            report = None
            if metric is not None:
                report = EvaluationRecorder(self.archive).load(reports[-1]["evaluation_id"])[-1][
                    "report"
                ]
            results.append(
                VersionSummary(
                    snapshot_id,
                    score,
                    order,
                    report["metrics"]
                    if report and all(item["status"] == "graded" for item in report["items"])
                    else {},
                    report["conditions"]["metrics"] if report else {},
                    conditions_id(report["conditions"]) if report else None,
                    per_task=(
                        task_scores(report, metric) if self.per_task_scores and report else {}
                    ),
                )
            )
        return tuple(results)

    def _cached_rollouts(self, parent_id, baseline):
        expected = {key: value for key, value in baseline["conditions"].items() if key != "tasks"}
        tasks = {task.task_id: task.content_id for task in self.tasks if task.split == "train"}
        cached = []
        for record in self.archive.query(purpose="train"):
            event = record["event"]
            if event.get("metadata", {}).get("invocation") == "manual":
                continue
            if event["snapshot"]["snapshot_id"] != parent_id or not event.get("metadata", {}).get(
                "complete"
            ):
                continue
            report = EvaluationRecorder(self.archive).load(event["evaluation_id"])[-1]["report"]
            conditions = report["conditions"]
            if {key: value for key, value in conditions.items() if key != "tasks"} != expected:
                continue
            if any(tasks.get(task) != content for task, content in conditions["tasks"]):
                continue
            cached.append(
                CachedRollout(
                    event["evaluation_id"],
                    parent_id,
                    tuple(task for task, _ in conditions["tasks"]),
                    operator_feedback(report),
                )
            )
        return tuple(cached)

    def _change_history(self, history):
        inherited = self.journal.get("branch:state")
        previous_changes = inherited["changes"] if inherited else {}
        summaries = []
        for attempt in history:
            if not attempt.parent_id or not attempt.candidate_id:
                continue
            saved = self.journal.get(f"{attempt.attempt_id}:change-summary")
            if saved is None:
                saved = previous_changes.get(attempt.attempt_id)
            if saved is not None:
                summaries.append(decode(saved["value"]))
        return tuple(summaries)

    def _model_configuration(self, attempt, stage, parent, execution_id):
        guarded_model = (
            stage == "filter"
            and self.model is not None
            and stage in self.operators
            and "model"
            in getattr(operator_class(self.operators[stage]), "required_capabilities", ())
        )
        if (stage not in ("optimize", "diagnose") and not guarded_model) or self.model is None:
            return None
        self.meter.check_budget()
        budget = dict(self.config["budget"])
        return dict(
            model=self.model,
            meter=budget,
            facts=UsageRecorder(self.archive).facts(),
            context=dict(
                run_id=self.archive.run_id,
                purpose="worker_usage",
                stage=stage,
                attempt_id=attempt,
                snapshot_id=parent.snapshot_id if parent is not None else None,
                scope_id=execution_id,
            ),
        )

    def _experiences(self):
        if self.experience is None:
            return ()
        from corsi.kernel.state.experience import history

        inherited = self.journal.get("branch:state")
        return tuple(inherited["experiences"] if inherited else ()) + history(self)

    def _ref(self, snapshot_id):
        return dict(run_id=self.archive.run_id, snapshot_id=snapshot_id)

    def _terminal(self, attempt, status, reason, *, parent=None, candidate=None, **fields):
        if parent is not None:
            fields["parent"] = self._ref(parent)
        if candidate is not None:
            fields["candidate"] = self._ref(candidate)
        if status == "failed":
            fields.update(stage=self.active_stage, failure_kind="operator")
            artifacts = []
            for ordinal in range(self.config["max_retries"] + 1):
                for fact in ("start", "execution"):
                    record = self.archive.get(
                        f"runtime:{attempt}:{self.active_stage}:{fact}:{ordinal}"
                    )
                    if record is not None:
                        artifacts.extend(record["event"]["artifacts"])
            self.journal.event(
                f"{attempt}:{self.active_stage}:stage-failure",
                "stage_result",
                attempt_id=attempt,
                status="failed",
                reason=reason,
                artifacts=artifacts,
                **fields,
            )
        self.journal.event(
            f"{attempt}:terminal",
            "attempt_finished",
            attempt_id=attempt,
            status=status,
            reason=reason,
            **fields,
        )

    def _finish_selected(self, reason, versions, selected, **extra):
        return self.journal.put(
            "run:finished",
            dict(
                status="stopped",
                run_id=self.archive.run_id,
                reason=reason,
                attempts=[
                    dict(
                        attempt_id=r["event"]["attempt_id"],
                        terminal=self.archive.attempt(r["event"]["attempt_id"])["terminal"],
                    )
                    for r in self.archive.query(kind="attempt_started")
                ],
                versions=versions,
                selected_version=selected,
                usage=self.meter.summary() if self.meter else None,
                **extra,
            ),
        )

