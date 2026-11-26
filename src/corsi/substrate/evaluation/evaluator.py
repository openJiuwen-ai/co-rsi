# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Evaluation scheduling. Adapters own bounded calls and isolated workspaces.

The save callback durably stores each fact before scheduling can advance. Storage
errors propagate; callers retry persistence, never restart a completed target.
"""

import copy
import hashlib
import json
import math
import random
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from typing import Protocol

from corsi.contracts.evaluation import EvalReport, validate_report
from corsi.contracts.evaluation import validate_comparable as validate_comparable
from corsi.substrate.metering.llm_meter import BudgetExhausted, CallContext
from corsi.substrate.telemetry.runtime_logging import emit


@dataclass(frozen=True)
class Task:
    task_id: str
    content_id: str
    split: str
    public_input: dict
    repetition: int = 0
    seed: int | None = None

    def __post_init__(self):
        from corsi.compatibility import SPLITS

        object.__setattr__(self, "split", SPLITS.get(self.split, self.split))


@dataclass(frozen=True)
class Recovery:
    max_retries: int = 2
    initial_delay: float = 1
    max_delay: float = 30


class ExecutionUncertain(RuntimeError):
    """A previous call cannot yet be proven terminated and safe to resume."""


class AdapterError(Exception):
    """Explicit infrastructure classification, never inferred from missing output."""

    def __init__(
        self, reason, *, retryable=False, fatal=False, cancelled=False, wait=0, facts=None
    ):
        super().__init__(reason)
        self.retryable = retryable
        self.fatal = fatal
        self.cancelled = cancelled
        self.wait = wait
        self.facts = copy.deepcopy(facts) if facts is not None else {}


class TargetAdapter(Protocol):
    execution_timeout: float

    @classmethod
    def normalize_config(cls, config: dict, *, base_dir) -> dict: ...

    @classmethod
    def from_runtime(cls, config: dict, runtime: dict) -> "TargetAdapter": ...

    def execute(self, snapshot_id: str, task: Task, *, timeout: float) -> dict:
        """Return JSON output/facts; terminate before return, even on timeout.

        Each call starts in a clean environment without private grading files.
        Persist referenced output files before destroying the workspace. Raise
        retryable only after confirming old execution ended and repetition is safe.
        """
        ...


class BenchmarkAdapter(Protocol):
    grading_timeout: float
    grader_id: str
    runtime_id: str
    metrics: dict
    failure_scores: dict | None

    @classmethod
    def normalize_config(cls, config: dict, *, base_dir) -> dict: ...

    @classmethod
    def prepare(cls, config: dict, context) -> dict:
        """Persist fixed task resources and return the PreparedBenchmark structure."""
        ...

    @classmethod
    def from_runtime(cls, config: dict, runtime: dict) -> "BenchmarkAdapter": ...

    def grade(self, task: Task, output: dict, *, timeout: float) -> dict:
        """Return named metrics or {scores, artifacts[, public_feedback]}.

        Artifacts remain private. Optional public_feedback is an adapter-owned,
        explicitly sanitized projection, never an automatic copy of grading logs.
        """
        ...

    def aggregate(self, scores: list[dict]) -> dict:
        """Apply declared units, directions and aggregation rules."""
        ...


def _finite(value):
    return type(value) in (float, int) and math.isfinite(value)


def _json(value):
    return json.loads(json.dumps(value, allow_nan=False, sort_keys=True))


def _identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def operator_feedback(report: dict) -> dict | None:
    """Allowlist Validation feedback; Test is never an operator input."""
    if report["split"] == "test":
        return None
    if report["split"] == "train":
        feedback = copy.deepcopy(report)
        for item in feedback["items"]:
            # Grading-service diagnostics may contain private answers/configuration.
            if item.get("failed_stage") == "grade":
                item["reason"] = "Grading failed; private grading diagnostics withheld"
            item["calls"] = [call for call in item["calls"] if call["stage"] == "execute"]
        return feedback
    visible = {
        key: copy.deepcopy(report[key])
        for key in ("evaluation_id", "snapshot_id", "split", "metrics", "complete", "coverage")
    }
    public = [
        {key: copy.deepcopy(item[key]) for key in ("task_id", "repetition", "public_feedback")}
        for item in report["items"]
        if isinstance(item.get("public_feedback"), dict)
    ]
    if public:
        visible["public_feedback"] = public
    return visible


def validation_feedback(report):
    """Validation scores for Gate; private answers, outputs and grading diagnostics stay hidden."""
    if report["split"] != "val":
        raise ValueError("Gate projection requires a Validation report")
    result = operator_feedback(report)
    result["conditions"] = copy.deepcopy(report["conditions"])
    result["usage_complete"] = all(
        ((call.get("result") or call.get("failure_facts", {})).get("token_usage") or {}).get(
            "complete",
            not (
                report["conditions"].get("require_all_attempted")
                or report["conditions"].get("require_all_graded")
            ),
        )
        for item in report["items"]
        for call in item["calls"]
        if call["stage"] == "execute"
    )
    result["items"] = [
        {key: copy.deepcopy(item[key]) for key in ("task_id", "repetition", "status", "scores")}
        for item in report["items"]
    ]
    return result


class Evaluator:
    def __init__(
        self,
        tasks: tuple[Task, ...],
        target: TargetAdapter,
        benchmark: BenchmarkAdapter,
        save: Callable[[dict], None],
        *,
        usage_meter=None,
        call_runner=None,
        parallel_runner=None,
        wall_clock=time.time,
        clock=time.monotonic,
        sleep=time.sleep,
        jitter=random.uniform,
    ):
        ids = [task.task_id for task in tasks]
        if len(ids) != len(set(ids)) or any(
            not task.task_id or not task.content_id or task.split not in ("train", "val", "test")
            for task in tasks
        ):
            raise ValueError("Invalid or overlapping dataset membership")
        self.usage_meter = usage_meter
        self.call_runner, self.recorder, self.wall_clock = call_runner, save, wall_clock
        self.parallel_runner, self._parallel_mode = parallel_runner, False
        self.halt_callback = None
        self.tasks = copy.deepcopy(tasks)
        self.target, self.benchmark = target, benchmark
        self.save = lambda fact: save(_json(fact))
        self.clock, self.sleep, self.jitter = clock, sleep, jitter
        self._val_conditions = {}

    def evaluate(self, **options) -> EvalReport:
        """Evaluate one plan; iterate exposes the same plan for shared scheduling."""
        steps = self.iterate(**options)
        try:
            try:
                factories = next(steps)
            except StopIteration as completed:
                return completed.value
            items = self.parallel_runner(factories, limit=options.get('parallelism', 1))
            try:
                steps.send(items)
            except StopIteration as completed:
                return completed.value
            raise RuntimeError('Evaluation yielded more than one item batch')
        finally:
            steps.close()

    def _failure_scores(self):
        scores = copy.deepcopy(self.benchmark.failure_scores)
        if scores is None:
            if not all(d.get("zero_is_failure") is True for d in self.benchmark.metrics.values()):
                raise ValueError(
                    "Benchmark must declare failure_scores or zero_is_failure for every metric"
                )
            scores = {name: 0 for name in self.benchmark.metrics}
        self._scores(scores)
        return scores

    def _scores(self, scores):
        if set(scores) != set(self.benchmark.metrics) or not all(
            _finite(v) for v in scores.values()
        ):
            raise ValueError("Invalid required metrics")

    def _item(self, *args, **kwargs):
        steps = self._item_steps(*args, **kwargs)
        try:
            next(steps)
        except StopIteration as end:
            return end.value
        finally:
            steps.close()
        raise RuntimeError('Cooperative evaluation requires the managed scheduler')


    def _conditions_tasks(self, split, task_ids):
        tasks = [task for task in self.tasks if task.split == split]
        if split not in ("train", "val", "test"):
            raise ValueError("Unknown split")
        if task_ids is not None:
            if (
                split != "train"
                or len(set(task_ids)) != len(task_ids)
                or not set(task_ids) <= {task.task_id for task in tasks}
            ):
                raise ValueError("Only a valid Train subset may be selected")
            tasks = [task for task in tasks if task.task_id in task_ids]
        return tasks

    def conditions(
        self, split, *, task_ids=None, repetitions=1, seed=None,
        execution_timeout=None, grading_timeout=None, include_execution_inputs=False,
    ):
        """Return the conditions used by evaluation without dispatching a call."""
        tasks = self._conditions_tasks(split, task_ids)
        if execution_timeout is None:
            execution_timeout = self.target.execution_timeout
        if grading_timeout is None:
            grading_timeout = self.benchmark.grading_timeout
        failure_scores = self._failure_scores()
        conditions = _json(
            dict(
                tasks=[(t.task_id, t.content_id) for t in tasks],
                repetitions=repetitions,
                seed=seed,
                grader=self.benchmark.grader_id,
                runtime=self.benchmark.runtime_id,
                metrics=self.benchmark.metrics,
                failure_scores=failure_scores,
                execution_timeout=execution_timeout,
                grading_timeout=grading_timeout,
            )
        )
        if include_execution_inputs:
            conditions["execution_inputs"] = [
                [task.task_id, _identity(task.public_input)] for task in tasks
            ]
        if getattr(self.target, "allow_failure_scores", False):
            conditions["require_all_attempted"] = True
        elif getattr(self.target, "requires_usage", False):
            conditions["require_all_graded"] = True
        if not conditions["metrics"] or any(
            not isinstance(name, str)
            or not name
            or definition.get("direction") not in ("minimize", "maximize")
            or not definition.get("unit")
            or not definition.get("aggregation")
            for name, definition in conditions["metrics"].items()
        ):
            raise ValueError("Invalid metric definitions")
        return conditions

    def iterate(
        self,
        *,
        run_id: str,
        evaluation_id: str,
        snapshot_id: str,
        split: str,
        task_ids: tuple[str, ...] | None = None,
        attempt_id: str | None = None,
        repetitions: int = 1,
        parallelism: int = 1,
        recovery: Recovery | None = None,
        execution_timeout=None,
        grading_timeout=None,
        total_timeout=None,
        run_deadline=None,
        seed=None,
        include_execution_inputs=False,
        cancelled=lambda: False,
    ):
        from corsi.compatibility import SPLITS
        split = SPLITS.get(split, split)
        recovery = recovery if recovery is not None else Recovery()
        if type(parallelism) is not int or parallelism < 1:
            raise ValueError('Evaluation parallelism must be a positive integer')
        if parallelism > 1 and (self.parallel_runner is None or not hasattr(self.call_runner, 'iterate')):
            raise ValueError('Parallel evaluation requires a managed cooperative runner')
        self._parallel_mode = parallelism > 1
        tasks = self._conditions_tasks(split, task_ids)
        execution_timeout = (
            self.target.execution_timeout if execution_timeout is None else execution_timeout
        )
        grading_timeout = (
            self.benchmark.grading_timeout if grading_timeout is None else grading_timeout
        )
        if (
            type(repetitions) is not int
            or repetitions < 1
            or type(recovery.max_retries) is not int
            or recovery.max_retries < 0
            or any(not _finite(v) or v <= 0 for v in (execution_timeout, grading_timeout))
            or any(not _finite(v) or v < 0 for v in (recovery.initial_delay, recovery.max_delay))
            or (total_timeout is not None and (not _finite(total_timeout) or total_timeout <= 0))
        ):
            raise ValueError("Invalid evaluation limits")
        if run_deadline is not None and not _finite(run_deadline):
            raise ValueError("Invalid run deadline")
        if not all(isinstance(v, str) and v for v in (run_id, evaluation_id, snapshot_id)):
            raise ValueError("Missing evaluation identity")
        start = self.clock()
        started_at = self.wall_clock()
        deadline_epoch = min(
            started_at + total_timeout if total_timeout is not None else math.inf,
            run_deadline if run_deadline is not None else math.inf,
        )
        conditions = self.conditions(
            split, task_ids=task_ids, repetitions=repetitions, seed=seed,
            execution_timeout=execution_timeout, grading_timeout=grading_timeout,
            include_execution_inputs=include_execution_inputs,
        )
        if split == "val":
            fixed = self._val_conditions.setdefault(run_id, copy.deepcopy(conditions))
            if fixed != conditions:
                raise ValueError("Validation settings must remain fixed within a run")
        plan = dict(
            run_id=run_id,
            evaluation_id=evaluation_id,
            snapshot_id=snapshot_id,
            attempt_id=attempt_id,
            split=split,
            conditions=conditions,
            conditions_id=_identity(conditions),
            recovery=asdict(recovery),
            total_timeout=total_timeout,
            run_deadline=run_deadline,
        )
        if parallelism > 1:
            plan['parallelism'] = parallelism
        saved = self.recorder.load(evaluation_id) if hasattr(self.recorder, "load") else []
        if saved:
            original = saved[0]
            if original["kind"] != "plan" or any(original[k] != v for k, v in plan.items()):
                raise ValueError("Evaluation identity conflicts with its persisted plan")
            started_at, deadline_epoch = original["started_at"], original["deadline_epoch"]
            plan = {key: value for key, value in original.items() if key != "kind"}
            if saved[-1]["kind"] == "report":
                validate_report(saved[-1]["report"])
                emit(
                    "evaluation_reused",
                    evaluation_id=evaluation_id,
                    **({"attempt_id": attempt_id} if attempt_id is not None else {}),
                )
                return copy.deepcopy(saved[-1]["report"])
        else:
            plan.update(
                started_at=started_at,
                deadline_epoch=deadline_epoch if math.isfinite(deadline_epoch) else None,
            )
            self.save(dict(kind="plan", **plan))
        deadline = (
            start + max(0, deadline_epoch - self.wall_clock())
            if deadline_epoch is not None
            else math.inf
        )

        failure_scores = conditions["failure_scores"]
        items = []
        stopped = False
        if self._parallel_mode:
            parallel_stopped = [False]

            def item_steps(task, repetition):
                item = dict(task_id=task.task_id, repetition=repetition, snapshot_id=snapshot_id,
                            calls=[], status='not_started')
                prior = [fact for fact in saved
                    if fact.get('task_id', fact.get('item', {}).get('task_id')) == task.task_id
                    and fact.get('repetition', fact.get('item', {}).get('repetition')) == repetition]
                terminal = next((fact['item'] for fact in reversed(prior) if fact['kind'] == 'item'), None)
                if terminal is not None:
                    return copy.deepcopy(terminal)
                cancelled_item = lambda: cancelled() or parallel_stopped[0]
                try:
                    if prior or (not cancelled_item() and self.clock() < deadline):
                        halt = yield from self._item_steps(replace(task, repetition=repetition, seed=seed),
                            item, plan, recovery, deadline, execution_timeout, grading_timeout,
                            cancelled_item, prior)
                        parallel_stopped[0] = parallel_stopped[0] or halt
                        if halt and self.halt_callback is not None:
                            self.halt_callback()
                    if item['status'] == 'graded':
                        item['score_source'] = 'graded'
                    else:
                        item.update(scores=copy.deepcopy(failure_scores), score_source='failure')
                        item.setdefault('reason', 'Evaluation stopped before this item started')
                    self.save(dict(kind='item', **plan, item=_json(item)))
                    return item
                except BaseException:
                    parallel_stopped[0] = True
                    if self.halt_callback is not None:
                        self.halt_callback()
                    raise

            factories = [lambda task=task, repetition=repetition: item_steps(task, repetition)
                         for task in tasks for repetition in range(repetitions)]
            items = list((yield factories))
        for task in (() if self._parallel_mode else tasks):
            for repetition in range(repetitions):
                item = dict(
                    task_id=task.task_id,
                    repetition=repetition,
                    snapshot_id=snapshot_id,
                    calls=[],
                    status="not_started",
                )
                prior = [
                    fact
                    for fact in saved
                    if fact.get("task_id", fact.get("item", {}).get("task_id")) == task.task_id
                    and fact.get("repetition", fact.get("item", {}).get("repetition")) == repetition
                ]
                terminal = next((f["item"] for f in reversed(prior) if f["kind"] == "item"), None)
                if terminal is not None:
                    items.append(copy.deepcopy(terminal))
                    continue
                if not stopped and not prior:
                    stopped = cancelled() or self.clock() >= deadline
                if not stopped:
                    stopped = self._item(
                        replace(task, repetition=repetition, seed=seed),
                        item,
                        plan,
                        recovery,
                        deadline,
                        execution_timeout,
                        grading_timeout,
                        cancelled,
                        prior,
                    )
                if item["status"] == "graded":
                    item["score_source"] = "graded"
                else:
                    item.update(scores=copy.deepcopy(failure_scores), score_source="failure")
                    item.setdefault("reason", "Evaluation stopped before this item started")
                items.append(item)
                self.save(dict(kind="item", **plan, item=_json(item)))
        valid = [item["scores"] for item in items if item["status"] == "graded"]
        scores = [item["scores"] for item in items]
        metrics = self.benchmark.aggregate(copy.deepcopy(scores)) if scores else {}
        if metrics:
            self._scores(metrics)
        report = dict(
            **plan,
            items=items,
            metrics=metrics,
            planned=len(items),
            valid=len(valid),
            errors=sum(i["status"] == "error" for i in items),
            cancelled=sum(i["status"] == "cancelled" for i in items),
            not_started=sum(i["status"] == "not_started" for i in items),
            complete=bool(items) and (not conditions.get("require_all_graded", False) or len(valid) == len(items))
            and (not conditions.get("require_all_attempted", False) or all(i["status"] in ("graded", "error") for i in items)),
            failure_scored=len(items) - len(valid),
            coverage=len(valid) / len(items) if items else 0,
            denominator=len(scores),
            elapsed=self.wall_clock() - started_at,
            warning=None if len(valid) == len(items) and items else "Incomplete scoring coverage",
            missing_policy="failure_score",
        )
        validate_report(report)
        self.save(dict(kind="report", report=_json(report)))
        return report


    def _item_steps(
        self,
        task,
        item,
        plan,
        recovery,
        deadline,
        execution_timeout,
        grading_timeout,
        cancelled,
        prior=(),
    ):
        stage, output = "execute", None
        retries = 0
        previous_calls = {f["call"]["ordinal"]: f["call"] for f in prior if f["kind"] == "call"}
        previous_starts = {f["ordinal"]: f for f in prior if f["kind"] == "call_started"}
        previous_recoveries = {
            f["after_call"]: f for f in prior if f["kind"] == "recovery" and "after_call" in f
        }
        while True:
            ordinal = len(item["calls"])
            replay = previous_calls.get(ordinal)
            pending = previous_starts.get(ordinal)
            if replay is None and pending is None and (cancelled() or self.clock() >= deadline):
                item.update(status="cancelled", reason="cancelled or deadline", retries=retries)
                return True
            if (
                self.benchmark.grader_id != plan["conditions"]["grader"]
                or self.benchmark.runtime_id != plan["conditions"]["runtime"]
                or self.benchmark.metrics != plan["conditions"]["metrics"]
                or self._failure_scores() != plan["conditions"]["failure_scores"]
            ):
                item.update(
                    status="error",
                    reason="Benchmark configuration changed",
                    failure_kind="configuration",
                    failed_stage=stage,
                    retries=retries,
                )
                return True
            if self.usage_meter is not None and replay is None and pending is None:
                try:
                    self.usage_meter.check_budget()
                except BudgetExhausted:
                    item.update(status="cancelled", reason="budget_exhausted", retries=retries)
                    return True
            started = self.clock()
            timeout = min(
                execution_timeout if stage == "execute" else grading_timeout, deadline - started
            )
            failure = None
            execution_id = "evaluation:" + _identity(
                [plan["run_id"], plan["evaluation_id"], task.task_id, task.repetition, ordinal]
            )
            if replay is None and pending is None:
                self.save(
                    dict(
                        kind="call_started",
                        **plan,
                        task_id=task.task_id,
                        repetition=task.repetition,
                        ordinal=ordinal,
                        stage=stage,
                        retries=retries,
                        execution_id=execution_id,
                        call_started_at=self.wall_clock(),
                    )
                )
            result = None
            try:
                if replay is not None:
                    if replay["stage"] != stage:
                        raise ValueError("Saved call stage is inconsistent")
                    if replay["error"] is not None:
                        raise AdapterError(
                            replay["error"],
                            retryable=replay["retryable"],
                            fatal=replay.get("fatal", False),
                            cancelled=replay.get("cancelled", False),
                            wait=replay.get("wait", 0),
                            facts=replay["failure_facts"],
                        )
                    result = copy.deepcopy(replay["result"])
                elif pending is not None:
                    if self.call_runner is None:
                        raise ExecutionUncertain(
                            "Old evaluation call requires execution ownership verification"
                        )
                    result = self.call_runner.recover(execution_id)
                elif self.call_runner is not None:
                    retry_options = dict(previous_failures=[copy.deepcopy(c["failure_facts"])
                        for c in item["calls"] if c["stage"] == "execute" and c["error"]]) if (
                        stage == "execute" and hasattr(self.target, "execute_with_recovery")) else {}
                    arguments = (stage, copy.deepcopy(task), copy.deepcopy(output),
                                 plan['snapshot_id'], timeout, execution_id)
                    options = dict(deadline=plan['deadline_epoch'], **retry_options)
                    if self._parallel_mode:
                        result = yield from self.call_runner.iterate(*arguments, **options, cancelled=cancelled)
                    else:
                        result = self.call_runner.run(*arguments, **options)
                elif stage == "execute":
                    if hasattr(self.target, "execute_with_recovery"):
                        result = self.target.execute_with_recovery(plan["snapshot_id"], copy.deepcopy(task),
                            timeout=timeout, previous_failures=[copy.deepcopy(c["failure_facts"])
                            for c in item["calls"] if c["stage"] == "execute" and c["error"]])
                    else:
                        result = self.target.execute(plan["snapshot_id"], copy.deepcopy(task), timeout=timeout)
                else:
                    result = self.benchmark.grade(
                        copy.deepcopy(task), copy.deepcopy(output), timeout=timeout
                    )
                if stage == "execute":
                    result = _json(result)
                    allows_incomplete_usage = getattr(self.target, "allows_incomplete_usage", None)
                    recovered_usage = (
                        allows_incomplete_usage is not None
                        and isinstance(result, dict)
                        and result.get("status") == "completed"
                        and isinstance(result.get("output"), dict)
                        and allows_incomplete_usage(result["output"])
                    )
                    if getattr(self.target, "requires_usage", False) and not recovered_usage and (
                        not isinstance(result, dict)
                        or not isinstance(result.get("token_usage"), dict)
                        or result["token_usage"].get("complete") is not True
                    ):
                        raise AdapterError("Required external Agent usage is incomplete", fatal=True,
                                           facts=result if isinstance(result, dict) else {})
                    if (
                        not isinstance(result, dict)
                        or "output" not in result
                        or result.get("status") not in ("completed", "failed")
                        or not _finite(result.get("elapsed"))
                        or result["elapsed"] < 0
                        or any(not _finite(v) or v < 0 for v in result.get("usage", {}).values())
                    ):
                        raise ValueError(
                            "Target requires output, execution status and finite usage"
                        )
                else:
                    result = _json(result)
                    if not isinstance(result, dict):
                        raise ValueError("Grading result must be an object")
                    if isinstance(result.get("scores"), dict):
                        if set(result) - {"scores", "artifacts", "public_feedback", "token_usage"} or not isinstance(
                            result["artifacts"], list
                        ):
                            raise ValueError("Grading evidence requires scores and artifacts")
                        if "public_feedback" in result and not isinstance(result["public_feedback"], dict):
                            raise ValueError("Public grading feedback must be an explicit object")
                        self._scores(result["scores"])
                    else:
                        self._scores(result)
            except BudgetExhausted:
                item.update(status="cancelled", reason="budget_exhausted", retries=retries)
                return True
            except (ValueError, TypeError) as exc:
                failure = AdapterError(f"Invalid {stage} result: {exc}",
                    facts={"token_usage": result["token_usage"]} if isinstance(result, dict) and "token_usage" in result else {})
                result = None
            except AdapterError as exc:
                failure = exc
                result = None
            if (
                replay is None
                and pending is None
                and not getattr(self.call_runner, "enforces_timeout", False)
                and self.clock() - started > timeout
                and failure is None
            ):
                failure = AdapterError("Adapter exceeded its time limit", fatal=True)
            call = dict(
                stage=stage,
                ordinal=len(item["calls"]),
                elapsed=self.clock() - started,
                result=result,
                error=str(failure) if failure else None,
                retryable=failure.retryable if failure else False,
                fatal=failure.fatal if failure else False,
                cancelled=failure.cancelled if failure else False,
                wait=failure.wait if failure else 0,
                failure_facts=failure.facts if failure else {},
            )
            if replay is None and self.call_runner is not None:
                execution = getattr(self.call_runner, "last_execution", None)
                if execution is not None:
                    call["execution"] = execution
            call = copy.deepcopy(replay) if replay is not None else call
            emit("evaluation_call_reused" if replay is not None else "evaluation_call_completed",
                 evaluation_id=plan["evaluation_id"],
                 task_id=task.task_id, stage=stage, execution_id=execution_id,
                 ordinal=ordinal, error=call["error"],
                 **({"attempt_id": plan["attempt_id"]} if plan["attempt_id"] is not None else {}))
            item["calls"].append(call)
            if replay is None:
                self.save(
                    dict(
                        kind="call",
                        **plan,
                        task_id=task.task_id,
                        repetition=item["repetition"],
                        call=_json(call),
                    )
                )
            usage_source = result if result is not None else (failure.facts if failure else {})
            if self.usage_meter is not None:
                component = self.target if stage == "execute" else self.benchmark
                metering = getattr(component, "metering", "none")
                report_usage = usage_source.get("token_usage")
                if not isinstance(report_usage, dict):
                    report_usage = {}
                self.usage_meter.record(
                    f"{plan['evaluation_id']}:{task.task_id}:{task.repetition}:{len(item['calls'])}",
                    CallContext(
                        plan["run_id"], "target_usage" if stage == "execute" else "grading_usage",
                        stage, attempt_id=plan["attempt_id"], evaluation_id=plan["evaluation_id"],
                        snapshot_id=plan["snapshot_id"], task_id=task.task_id,
                    ),
                    report_usage.get("usage"),
                    provider=report_usage.get("provider", getattr(component, "usage_provider", "")),
                    model=report_usage.get("model", getattr(component, "usage_model", "")),
                    granularity=report_usage.get("granularity", "aggregate"),
                    call_count=report_usage.get("call_count"), scope_id=report_usage.get("scope_id"),
                    normalization=report_usage.get("normalization"),
                    complete=report_usage.get("complete", True) is True,
                    metering=metering,
                )
            if failure is None:
                if stage == "execute":
                    output, stage = result, "grade"
                    continue
                scores = result["scores"] if isinstance(result.get("scores"), dict) else result
                usage_metric = getattr(self.target, "usage_metric", None)
                if usage_metric in scores:
                    scores = copy.deepcopy(scores)
                    scores[usage_metric] = sum(
                        sum((((call.get("result") or call.get("failure_facts", {})).get("token_usage") or {}).get(
                            "usage") or {}).get(key, 0) or 0 for key in ("input_tokens", "output_tokens"))
                        for call in item["calls"] if call["stage"] == "execute")
                item.update(status="graded", scores=scores, retries=retries)
                if isinstance(result.get("public_feedback"), dict):
                    item["public_feedback"] = copy.deepcopy(result["public_feedback"])
                return False
            if (
                failure.cancelled
                or failure.fatal
                or not failure.retryable
                or retries >= recovery.max_retries
            ):
                if stage == "grade" and isinstance(failure.facts.get("public_feedback"), dict):
                    item["public_feedback"] = _json(failure.facts["public_feedback"])
                item.update(
                    status="cancelled" if failure.cancelled else "error",
                    reason=str(failure),
                    failure_kind="facility"
                    if failure.fatal
                    else (
                        "cancelled"
                        if failure.cancelled
                        else ("retry_exhausted" if failure.retryable else "permanent")
                    ),
                    failed_stage=stage,
                    retries=retries,
                )
                return failure.cancelled or failure.fatal
            restored_recovery = previous_recoveries.get(ordinal)
            if restored_recovery is not None:
                retries = restored_recovery["retry"]
                if ordinal + 1 not in previous_starts:
                    self.sleep(
                        min(
                            max(0, restored_recovery["wake_at"] - self.wall_clock()),
                            max(0, deadline - self.clock()),
                        )
                    )
                continue
            wait = max(
                failure.wait,
                self.jitter(
                    0, min(recovery.max_delay, recovery.initial_delay * 2 ** min(retries, 1023))
                ),
            )
            if not _finite(wait) or wait < 0:
                raise ValueError("Invalid adapter retry delay")
            retries += 1
            self.save(
                dict(
                    kind="recovery",
                    **plan,
                    task_id=task.task_id,
                    repetition=item["repetition"],
                    retry=retries,
                    after_call=ordinal,
                    wake_at=self.wall_clock() + wait,
                    wait=wait,
                    reason=str(failure),
                )
            )
            emit("evaluation_retry", evaluation_id=plan["evaluation_id"],
                 task_id=task.task_id, execution_id=execution_id, next_ordinal=ordinal + 1, reason=str(failure))
            self.sleep(min(wait, max(0, deadline - self.clock())))


# Deprecated projection import.
gate_feedback = validation_feedback
