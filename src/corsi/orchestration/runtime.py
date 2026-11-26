# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Managed operator execution, durable state and version capabilities."""

import json
from dataclasses import asdict, dataclass, replace

from corsi.compatibility import renamed_keywords
from corsi.contracts.models import ArtifactRef
from corsi.contracts.validation import InvalidEvaluationResult, InvalidOperatorOutput
from corsi.kernel.execution.supervisor import ExecutionFailed, decode, encode
from corsi.substrate.metering.llm_meter import BudgetExhausted
from corsi.substrate.storage.run_events import event_operation
from corsi.substrate.storage.snapshot_store import ScopeViolation


@dataclass(frozen=True)
class CallResult:
    key: str
    value: object = None
    error: Exception | None = None

    @property
    def failed(self):
        return self.error is not None


@dataclass(frozen=True)
class BoundOperator:
    """A stage with substrate-owned input adaptation and output validation."""

    stage: str
    prepare: object
    validate: object
    complete: object = None
    role: str | None = None
    managed_inputs: bool = False


def _identity(value):
    """Normalize mapping order without erasing tuple or model type identity."""
    encoded = encode(value)

    def normalize(item):
        if isinstance(item, list):
            return [normalize(v) for v in item]
        if isinstance(item, dict):
            if "$map" in item:
                return {
                    "$map": sorted(
                        [[k, normalize(v)] for k, v in item["$map"]],
                        key=lambda pair: json.dumps(pair[0], sort_keys=True),
                    )
                }
            return {k: normalize(v) for k, v in item.items()}
        return item

    return normalize(encoded)


_BUSINESS_FAILURES = (
    ExecutionFailed,
    InvalidOperatorOutput,
    InvalidEvaluationResult,
    ScopeViolation,
)


def _restore_failure(saved):
    if saved["category"] == "ExecutionFailed":
        return ExecutionFailed(decode(saved["result"]))
    if saved["category"] in ("ScopeViolation", "SurfaceViolation"):
        from corsi.substrate.storage.scope_guard import RuleMatch, ScopeViolationDetail

        details = tuple(
            ScopeViolationDetail(
                **dict(
                    item, matched_rules=tuple(RuleMatch(**rule) for rule in item["matched_rules"])
                )
            )
            for item in saved["violations"]
        )
        return ScopeViolation(
            saved["paths"], violations=details, unmanaged_paths=tuple(saved["unmanaged_paths"])
        )
    classes = {cls.__name__: cls for cls in _BUSINESS_FAILURES}
    return classes[saved["category"]](saved["reason"])


class OrchestrationRuntime:
    def __init__(self, kernel):
        self._kernel = kernel
        from .operators import OperatorBindings

        self.operators = OperatorBindings(kernel)

    @property
    def run_id(self):
        return self._kernel.archive.run_id

    @event_operation
    def call(self, operator, *, input, key, adapt_inputs=None):
        return self._kernel.coordinator.run_calls(
            [lambda: self._call_steps(operator, input=input, key=key, adapt_inputs=adapt_inputs)],
            contexts=[self._call_context(key)],
        )[0]

    def _call_steps(self, operator, *, input, key, adapt_inputs=None):
        if not isinstance(key, str) or not key or key.startswith("runtime:"):
            raise ValueError("Expected a nonempty logical call key")
        if not isinstance(operator, BoundOperator):
            raise TypeError("Expected a bound operator")
        prepared = None if operator.managed_inputs else operator.prepare(input)
        attempt = input["attempt"] if prepared is None else prepared[0]
        if not self.started(attempt):
            raise ValueError("Attempt must be started before operator execution")
        role = operator.role or operator.stage
        if role not in self._kernel.operators:
            raise InvalidOperatorOutput(f"Operator stage is not bound: {role}")
        identity = dict(
            stage=operator.stage,
            role=role,
            input=_identity(input),
            implementation=self._kernel.config["operators"][role],
        )
        if adapt_inputs is not None:
            if prepared is not None:
                raise ValueError("Input adapters require managed inputs")
            identity["input_adapter"] = f"{adapt_inputs.__module__}.{adapt_inputs.__qualname__}"
        # Compare before result reuse: a key cannot silently alias different input.
        self._kernel.journal.put(f"call:{key}:identity", identity)
        self._kernel.journal.put(f"call:{key}:attempt", dict(attempt_id=attempt))
        terminal_key = f"call:{key}:terminal"
        terminal = (
            self._kernel.journal.get(terminal_key) if self._kernel.runtime_schema_version else None
        )
        if terminal is not None:
            self._record_call(operator, attempt, key, terminal)
            self._kernel.journal.event(
                f"reused:{key}",
                "recovery_recorded",
                action="reused",
                call_id=key,
                attempt_id=attempt,
                artifacts=self._kernel.archive.get(f"runtime:call:{key}:terminal")["event"][
                    "artifacts"
                ],
            )
            if terminal["status"] == "failed":
                raise _restore_failure(terminal["error"])
            return decode(terminal["value"])
        stop = self.stop_reason()
        if stop and self._kernel.journal.get(key) is None:
            raise BudgetExhausted(stop)
        try:
            self._kernel.active_stage = operator.stage
            if prepared is None:
                recorded_parent = self.parent(attempt)
                if (
                    input.get("parent") not in (None, recorded_parent)
                    and recorded_parent is not None
                ):
                    raise InvalidOperatorOutput(
                        "Input parent differs from the recorded attempt parent"
                    )
                bound = self._bind_inputs(operator.stage, input, key)
                if adapt_inputs is not None:
                    bound = dict(
                        bound, ctx=replace(bound["ctx"], inputs=adapt_inputs(bound["ctx"].inputs))
                    )
                prepared = operator.prepare(bound)
            _, args, parent = prepared
            value = yield from self._kernel._stage_steps(
                attempt,
                operator.stage,
                args,
                lambda value: operator.validate(value, input),
                parent=parent,
                call_key=key,
                role=role,
            )
            if operator.complete is not None:
                value = operator.complete(value, input, key)
        except _BUSINESS_FAILURES as exc:
            error = dict(category=type(exc).__name__, reason=str(exc))
            if isinstance(exc, ScopeViolation):
                error.update(
                    paths=list(exc.paths),
                    violations=[asdict(v) for v in exc.violations],
                    unmanaged_paths=list(exc.unmanaged_paths),
                )
            if isinstance(exc, ExecutionFailed):
                error["result"] = encode(exc.result)
            if self._kernel.runtime_schema_version:
                terminal = self._kernel.journal.put(
                    terminal_key, dict(status="failed", error=error)
                )
                self._record_call(operator, attempt, key, terminal)
            raise
        self._kernel.checkpoint("call:completed")
        if self._kernel.runtime_schema_version:
            terminal = self._kernel.journal.put(
                terminal_key, dict(status="completed", value=encode(value))
            )
            self._record_call(operator, attempt, key, terminal)
            self._kernel.checkpoint("call:committed")
        return value

    def _bind_inputs(self, stage, item, key):
        refs = item.get("artifacts", {})
        values = item.get("inputs", {})
        if not refs and not values:
            return item
        if values.keys() & refs.keys():
            raise InvalidOperatorOutput("Explicit and artifact inputs must have distinct names")
        sources = {
            "diagnose": {"rollout", "optimize", "gate"},
            "optimize": {"diagnose"},
            "filter": {"optimize"},
            "gate": {"optimize"},
        }
        merged = dict(values)
        for argument, ref in refs.items():
            if not isinstance(ref, ArtifactRef) or ref.call_key == key:
                raise InvalidOperatorOutput(f"Invalid artifact source for {argument}")
            source = self._kernel.journal.get(f"call:{ref.call_key}:identity")
            if source is None and stage == "diagnose":
                inherited = self._checkpoint_artifact(ref.call_key, ref.name)
                if inherited and inherited["stage"] in ("optimize", "gate"):
                    if inherited["stage"] != "gate" or inherited["train_feedback"]:
                        merged[argument] = inherited["value"]
                        continue
            if source is None or source["stage"] not in sources.get(stage, ()):
                raise InvalidOperatorOutput(
                    f"Artifact source {ref.call_key} is not visible to {stage}"
                )
            if source["stage"] == "gate":
                gate_input = decode(source["input"])
                if (
                    not gate_input.get("full_feedback")
                    or gate_input["child_report"]["split"] != "train"
                ):
                    raise InvalidOperatorOutput(
                        f"Gate source {ref.call_key} is not based on Train feedback"
                    )
            terminal = self._kernel.journal.get(f"call:{ref.call_key}:terminal")
            if terminal is None or terminal["status"] != "completed":
                raise InvalidOperatorOutput(
                    f"Artifact source {ref.call_key} is not a committed successful call"
                )
            source_value = decode(terminal["value"])
            if stage in ("filter", "gate"):
                target = (
                    item["mutation"]["snapshot_id"]
                    if stage == "filter"
                    else item["child_report"]["snapshot_id"]
                )
                if source_value.get("snapshot_id") != target:
                    raise InvalidOperatorOutput(
                        f"Artifact source {ref.call_key} belongs to a different candidate"
                    )
            merged[argument] = self.artifact(ref.call_key, ref.name, required=True)
        return dict(item, ctx=replace(item["ctx"], inputs=merged))

    def _call_context(self, key):
        import hashlib

        return dict(
            call_id=key,
            trace_id=hashlib.sha256(self._kernel.archive.run_id.encode()).hexdigest()[:32],
            span_id=hashlib.sha256(key.encode()).hexdigest()[:16],
        )

    def _record_call(self, operator, attempt, key, terminal):
        if self._kernel.archive.get(f"{key}:call-result") is not None:
            return
        import hashlib

        record = self._kernel.archive.get(f"runtime:call:{key}:terminal")
        artifacts = list(record["event"]["artifacts"])
        if terminal["status"] == "completed":
            published = self._artifact_record(key)
            if published is not None:
                artifacts.extend(published["event"]["artifacts"])
        fields = dict(
            call_id=key,
            attempt_id=attempt,
            status=terminal["status"],
            metadata=dict(stage=operator.stage, role=operator.role or operator.stage),
            artifacts=artifacts,
            trace_id=hashlib.sha256(self._kernel.archive.run_id.encode()).hexdigest()[:32],
            span_id=hashlib.sha256(key.encode()).hexdigest()[:16],
        )
        if terminal["status"] == "failed":
            fields.update(failure_kind="operator", reason=terminal["error"]["reason"])
        self._kernel.journal.event(f"{key}:call-result", "call_result", **fields)

    @event_operation
    def map(self, operator, *, inputs, keys, batch_key=None, max_concurrency=None):
        inputs, keys = tuple(inputs), tuple(keys)
        if len(inputs) != len(keys) or any(
            not isinstance(k, str) or not k or k.startswith("runtime:") for k in keys
        ):
            raise ValueError("Batch inputs require one nonempty key each")
        if len(set(keys)) != len(keys):
            raise ValueError("Batch call keys must be unique")
        if not isinstance(operator, BoundOperator):
            raise TypeError("Expected a bound operator")
        if not self._kernel.runtime_schema_version and (
            batch_key is not None or max_concurrency not in (None, 1)
        ):
            raise ValueError("Legacy run uses the original serial map format")
        if max_concurrency is not None and (
            type(max_concurrency) is not int or max_concurrency < 1
        ):
            raise ValueError("max_concurrency must be a positive integer")
        if batch_key is None and self._kernel.runtime_schema_version:
            import hashlib

            batch_key = "map:" + hashlib.sha256(json.dumps(keys).encode()).hexdigest()
        if batch_key is not None:
            if not isinstance(batch_key, str) or not batch_key or batch_key.startswith("runtime:"):
                raise ValueError("Expected a nonempty batch key")
            role = operator.role or operator.stage
            self._kernel.journal.put(
                f"batch:{batch_key}:plan",
                dict(
                    schema_version=1,
                    keys=list(keys),
                    inputs=[_identity(item) for item in inputs],
                    stage=operator.stage,
                    role=role,
                    implementation=self._kernel.config["operators"][role],
                    aggregation="input_order",
                    concurrency=min(
                        self._kernel.coordinator.call_limit,
                        max_concurrency or self._kernel.coordinator.call_limit,
                    ),
                ),
            )
        factories = [
            lambda item=item, key=key: self._result_steps(operator, item, key)
            for item, key in zip(inputs, keys, strict=True)
        ]
        results = self._kernel.coordinator.run_calls(
            factories, limit=max_concurrency, contexts=[self._call_context(key) for key in keys]
        )
        if self._kernel.runtime_schema_version:
            value = dict(
                keys=list(keys),
                statuses=["failed" if item.failed else "completed" for item in results],
            )
            previous = self._kernel.journal.get(f"batch:{batch_key}:result")
            if previous is None:
                self._kernel.journal.put(f"batch:{batch_key}:result", value)
            elif any(previous.get(k) != v for k, v in value.items()):
                raise ValueError("Batch result identity conflict")
        return results

    def _result_steps(self, operator, item, key):
        try:
            value = yield from self._call_steps(operator, input=item, key=key)
        except (
            ExecutionFailed,
            InvalidOperatorOutput,
            InvalidEvaluationResult,
            ScopeViolation,
        ) as exc:
            request = self._kernel.journal.get(f"call:{key}:attempt")
            artifacts = []
            for ordinal in range(self._kernel.config["max_retries"] + 1):
                for suffix in ("start", "execution"):
                    saved = self._kernel.archive.get(f"runtime:{key}:{suffix}:{ordinal}")
                    if saved is not None:
                        artifacts.extend(saved["event"]["artifacts"])
            if request is not None:
                self._kernel.journal.event(
                    f"{key}:call-failure",
                    "stage_result",
                    attempt_id=request["attempt_id"],
                    stage=operator.stage,
                    status="failed",
                    failure_kind="operator",
                    reason=str(exc),
                    artifacts=artifacts,
                    metadata=dict(
                        call_schema_version=1, step_id=key, role=operator.role or operator.stage
                    ),
                )
            return CallResult(key, error=exc)
        else:
            return CallResult(key, value=value)

    def load_state(self, key):
        saved = self._kernel.journal.get(f"orchestration:{key}")
        return None if saved is None else decode(saved["value"])

    def save_state(self, *, key, value):
        saved = self._kernel.journal.put(f"orchestration:{key}", dict(value=encode(value)))
        return decode(saved["value"])

    @property
    def max_attempts(self):
        return self._kernel.config["max_attempts"]

    def terminal(self, attempt):
        record = self._kernel.archive.get(f"{attempt}:terminal")
        return None if record is None else record["event"]

    def started(self, attempt):
        return self._kernel.archive.get(f"{attempt}:start") is not None

    def start(self, attempt, *, parent=None, evolution_round=None, control=False, round_number=None):
        fields = {}
        if evolution_round is not None or control:
            fields["metadata"] = dict(evolution_round=evolution_round, control=control)
        if round_number is not None:
            saved = self._kernel.archive.get(f"{attempt}:start")
            if saved is None or "round" in saved["event"].get("metadata", {}):
                fields.setdefault("metadata", {})["round"] = round_number
        if parent is not None:
            self.snapshot(parent)
            fields["parent"] = self._kernel._ref(parent)
        self._kernel.journal.event(
            f"{attempt}:start", "attempt_started", attempt_id=attempt, **fields)

    def parent(self, attempt):
        started = self._kernel.archive.get(f"{attempt}:start")
        if started is not None and "parent" in started["event"]:
            return started["event"]["parent"]["snapshot_id"]
        selected = self._kernel.journal.get(f"{attempt}:parent")
        if selected is not None:
            return selected["snapshot_id"]
        legacy = self._kernel.journal.get(f"{attempt}:select")
        return None if legacy is None else getattr(decode(legacy["value"]), "parent_id", None)

    def register_parent(self, attempt, parent):
        if not self.started(attempt):
            raise ValueError("Attempt must start before recording its parent")
        if self.parent(attempt) not in (None, parent):
            raise ValueError("Attempt parent differs from its recorded parent")
        self.snapshot(parent)
        self._kernel.journal.put(f"{attempt}:parent", dict(snapshot_id=parent))

    def stop_reason(self):
        return self._kernel._stop()

    def context(self, attempt, *, baseline=None):
        import hashlib
        import json

        from corsi.contracts.models import OperatorContext
        from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder

        kernel = self._kernel
        metric = kernel.config["primary_metric"]
        config = {}
        if metric is not None:
            if baseline is None:
                baseline = EvaluationRecorder(kernel.archive).load("baseline")[-1]["report"]
            if metric not in baseline["conditions"]["metrics"]:
                raise ValueError("Primary metric is not declared by Benchmark")
            config = dict(
                primary_metric=metric,
                direction=baseline["conditions"]["metrics"][metric]["direction"],
            )
        seed = int.from_bytes(
            hashlib.sha256(json.dumps([kernel.config["run_seed"], attempt]).encode()).digest()[:8],
            "big",
        )
        return OperatorContext(
            call_id=attempt,
            config=dict(
                config, run_id=kernel.archive.run_id, seed=seed, step=int(attempt.split("-")[1])
            ),
        )

    def versions(self, ids):
        return self._kernel._versions(ids)

    def rollout_input(self, attempt, parent, ctx, *, key=None):
        import json

        from corsi.contracts.models import TrainTask
        from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder

        kernel = self._kernel
        baseline = EvaluationRecorder(kernel.archive).load("baseline")[-1]["report"]
        cache_key = f"{attempt}:rollout-cache" if key is None else f"{key}:rollout-cache"
        saved = kernel.journal.get(cache_key)
        if saved is None:
            cached = kernel._cached_rollouts(parent, baseline)
            saved = kernel.journal.put(cache_key, dict(value=encode(cached)))
        return dict(
            attempt=attempt,
            parent=parent,
            ctx=ctx,
            cached=decode(saved["value"]),
            tasks=tuple(
                TrainTask(t.task_id, json.dumps(t.public_input))
                for t in kernel.tasks
                if t.split == "train"
            ),
        )

    def record_candidate(self, attempt, parent, mutation, report):
        from corsi.substrate.storage.change_summary import summarize_change

        kernel = self._kernel
        candidate = mutation["snapshot_id"]
        kernel.journal.event(
            f"{attempt}:candidate",
            "snapshot_recorded",
            attempt_id=attempt,
            snapshot=kernel._ref(candidate),
        )
        summary = summarize_change(
            kernel.snapshots.view(kernel.snapshots.load(parent), kernel.scope),
            kernel.snapshots.view(kernel.snapshots.load(candidate), kernel.scope),
            decode(mutation["diff"]),
            report["conditions"],
        )
        kernel.journal.put(f"{attempt}:change-summary", dict(value=encode(summary)))

    def gate_reports(self, attempt, parent, candidate, *, parent_report=None, score_train=True):
        from corsi.contracts.validation import validate_gate_inputs
        from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder

        kernel = self._kernel
        kernel.active_stage = "gate"
        if score_train and kernel.config.get("candidate_train", False):
            kernel._evaluate(f"{attempt}:candidate-train", candidate, "train", attempt)
        if parent_report is None:
            parent_report = kernel._evaluate(f"{attempt}:parent-val", parent, "val", attempt)
        child_report = kernel._evaluate(f"{attempt}:candidate-val", candidate, "val", attempt)
        baseline = EvaluationRecorder(kernel.archive).load("baseline")[-1]["report"]
        if parent_report["conditions"] != baseline["conditions"]:
            raise ValueError("Validation configuration differs from the fixed baseline")
        return validate_gate_inputs(
            child_report,
            parent_report,
            candidate_id=candidate,
            parent_id=parent,
            conditions=parent_report["conditions"],
        )

    def finish_attempt(self, attempt, status, reason, **fields):
        if status not in ("no_change", "rejected_filter", "rejected_gate", "failed"):
            raise ValueError("Retained versions require a dedicated evidence check")
        registered = self.parent(attempt)
        if registered is not None:
            if fields.get("parent") not in (None, registered):
                raise ValueError("Attempt result differs from the recorded parent")
            fields["parent"] = registered
        return self._kernel._terminal(attempt, status, reason, **fields)

    def retain_update(self, attempt, parent, candidate, reason, *, reports=(), decision=None):
        mutation = self._kernel.journal.get(f"{attempt}:optimize")
        guard = self._kernel.journal.get(f"{attempt}:filter")
        if (
            mutation is None
            or decode(mutation["value"])["snapshot_id"] != candidate
            or guard is None
            or not decode(guard["value"]).accepted
            or self.snapshot(candidate).parent_id != parent
        ):
            raise ValueError("Learning update requires the recorded mutation and passing Filter")
        guard_identity = self._kernel.journal.get(f"call:{attempt}:filter:identity")
        if guard_identity is None:
            raise ValueError("Learning update requires the recorded Filter input")
        guard_input = decode(guard_identity["input"])
        if guard_input["parent"] != parent or guard_input["mutation"]["snapshot_id"] != candidate:
            raise ValueError("Learning update differs from the checked candidate")
        if decision is not None:
            for report in reports:
                self.require_recorded_report(report)
            saved = self._kernel.journal.get(f"{attempt}:gate")
            identity = self._kernel.journal.get(f"call:{attempt}:gate:identity")
            if (
                saved is None
                or decode(saved["value"]) != decision
                or not decision.accepted
                or identity is None
                or identity.get("role") != "gate"
                or len(reports) != 2
            ):
                raise ValueError("Learning update requires its recorded evaluation decision")
            original = decode(identity["input"])
            if (
                any(r["split"] != "train" or not r["complete"] for r in reports)
                or reports[0]["snapshot_id"] != parent
                or reports[1]["snapshot_id"] != candidate
                or reports[0]["conditions"] != reports[1]["conditions"]
                or _identity(original["parent_report"]) != _identity(reports[0])
                or _identity(original["child_report"]) != _identity(reports[1])
            ):
                raise ValueError(
                    "Learning update evidence differs from the recorded Train decision"
                )
        elif reports:
            raise ValueError("Evaluation evidence requires a recorded decision")
        fields = dict(parent=parent, candidate=candidate)
        if reports:
            fields["evaluation_refs"] = self.evaluation_refs(reports)
        return self._kernel._terminal(attempt, "updated", reason, **fields)

    def conclude_gate(self, attempt, parent, candidate, decision, reports, *, accept, admission=False,
                      publish=True, evolution_round=None):
        saved = self._kernel.journal.get(f"{attempt}:gate")
        identity = self._kernel.journal.get(f"call:{attempt}:gate:identity")
        if identity is None or identity.get("role") != "gate":
            raise ValueError("Version decision requires formal Gate evidence")
        if saved is None or decode(saved["value"]) != decision:
            raise ValueError("Version decision requires recorded Gate evidence")
        if accept and not decision.accepted:
            raise ValueError("Acceptance requires a passing Gate decision")
        parent_report, child_report = reports
        for report in reports:
            self.require_recorded_report(report)
        from corsi.contracts.validation import validate_gate_inputs
        validate_gate_inputs(child_report, parent_report, candidate_id=candidate,
                             parent_id=parent, conditions=parent_report["conditions"])
        recorded = decode(identity["input"])
        if (any(r["split"] != "val" for r in reports)
                or _identity(recorded["parent_report"]) != _identity(parent_report)
                or _identity(recorded["child_report"]) != _identity(child_report)):
            raise ValueError("Version decision evidence differs from formal Gate input")
        if (parent_report["snapshot_id"] != parent
                or child_report["snapshot_id"] != candidate):
            raise ValueError("Gate evidence does not match the selected versions")
        if evolution_round is not None and (self.snapshot(candidate).parent_id != parent or self.parent(attempt) != parent):
            raise ValueError("Gate candidate ancestry differs from the recorded parent")
        fields = dict(parent=parent, candidate=candidate,
            evaluation_refs=[dict(run_id=self._kernel.archive.run_id,
                evaluation_id=r["evaluation_id"]) for r in reports])
        if evolution_round is not None:
            fields["metadata"] = dict(evolution_round=evolution_round)
        status = ("admitted" if admission else "promoted") if accept else "rejected_gate"
        if not publish:
            return dict(attempt=attempt, status=status, reason=decision.reason, fields=fields)
        self._kernel._terminal(attempt, status, decision.reason, **fields)
        self._kernel.checkpoint("promotion:committed")

    def evolution_tree(self, *, committed_only=True):
        """Read public archive-derived ancestry for either serial or branching runs."""
        from corsi.kernel.state.candidates import CandidateTree
        return CandidateTree(self._kernel.archive).summary(
            primary_metric=self._kernel.config["primary_metric"],
            eligible_ids=self.version_state()["population"], committed_only=committed_only)

    def commit_evolution_round(self, round_id, entries, *, attempts, selected):
        """Validate all branch decisions before atomically publishing their frontier.

        Intermediate terminals are durable but provisional. Only the final journal
        marker changes version_state; recovery can safely finish an interrupted commit.
        """
        key = f"evolution-round:{round_id}:commit"
        prepared, retained = [], []
        if len(set(attempts)) != len(attempts):
            raise ValueError("Duplicate round attempts")
        for row in entries:
            attempt = row["attempt"]
            if attempt not in attempts or any(p["attempt"] == attempt for p in prepared):
                raise ValueError("Decision does not belong to this round")
            mutation = self._kernel.journal.get(f"{attempt}:optimize")
            guard = self._kernel.journal.get(f"{attempt}:filter")
            identity = self._kernel.journal.get(f"call:{attempt}:filter:identity")
            if (mutation is None or decode(mutation["value"])["snapshot_id"] != row["candidate"]
                    or guard is None or not decode(guard["value"]).accepted or identity is None):
                raise ValueError("Round retention requires its recorded mutation and passing Filter")
            checked = decode(identity["input"])
            if checked["parent"] != row["parent"] or checked["mutation"]["snapshot_id"] != row["candidate"]:
                raise ValueError("Round candidate differs from its Filter input")
            prepared.append(self.conclude_gate(attempt, row["parent"], row["candidate"],
                row["decision"], row["reports"], accept=row["decision"].accepted,
                admission=True, publish=False, evolution_round=round_id))
            if row["decision"].accepted:
                retained.append(row["candidate"])
        for attempt in attempts:
            start = self._kernel.archive.get(f"{attempt}:start")
            if start is None or start["event"].get("metadata", {}).get("evolution_round") != round_id:
                raise ValueError("Attempt has no matching round identity")
            if attempt not in {p["attempt"] for p in prepared}:
                terminal = self.terminal(attempt)
                if terminal is None or terminal["status"] not in ("failed", "no_change", "rejected_filter", "rejected_gate"):
                    raise ValueError("Round contains an unfinished or unverified branch")
        if selected not in set(self.version_state()["population"]) | set(retained):
            raise ValueError("Selected version must belong to the retained frontier")
        for row in prepared:
            self._kernel._terminal(row["attempt"], row["status"], row["reason"], **row["fields"])
        result = self.record(key, dict(schema_version=1, round_id=round_id,
                           attempts=list(attempts), retained=list(dict.fromkeys(retained)), selected=selected))
        self.checkpoint("evolution:round-committed")
        return result

    def fail(self, attempt, reason):
        optimized = self._kernel.journal.get(f"{attempt}:optimize")
        self._kernel._terminal(
            attempt,
            "failed",
            reason,
            parent=self.parent(attempt),
            candidate=decode(optimized["value"])["snapshot_id"] if optimized else None,
        )

    @renamed_keywords(parent_gate_evaluation="parent_val_evaluation")
    def record_experience(self, event, *, parent_val_evaluation=None, respect_run_stop=False):
        if self._kernel.experience is not None:
            from corsi.kernel.state.experience import project, record_terminal

            record_terminal(
                self._kernel,
                event,
                parent_val_evaluation=parent_val_evaluation,
                respect_run_stop=respect_run_stop,
            )
            project(self._kernel)

    def finish(self, reason, versions):
        selected = None
        if versions and self.config["primary_metric"] is not None:
            report = self.evaluation_report("baseline")
            direction = report["conditions"]["metrics"][self.config["primary_metric"]]["direction"]
            sign = -1 if direction == "maximize" else 1
            selected = min(
                self.versions(versions),
                key=lambda v: (sign * v.val_score, -v.accepted_order, v.snapshot_id),
            ).snapshot_id
        return self.finish_selected(reason, versions, selected)

    @property
    def config(self):
        return self._kernel.config

    @property
    def tasks(self):
        return self._kernel.tasks

    def metric_calls(self):
        from corsi.kernel.evaluation.facts import metric_calls

        return metric_calls(self._kernel)

    def validation_report(self, snapshot_id):
        from corsi.kernel.evaluation.facts import validation_report

        return validation_report(self._kernel, snapshot_id)

    def snapshot(self, snapshot_id):
        return self._kernel.snapshots.load(snapshot_id)

    def record(self, key, value):
        return self._kernel.journal.put(key, value)

    def _require_retained(self, snapshot_id):
        initialized = self._kernel.journal.get("run")
        root = None if initialized is None else initialized["root_id"]
        retained = set(self.version_state()["population"])
        if snapshot_id != root and snapshot_id not in retained:
            raise ValueError("Version must have a recorded retention decision")

    def promote(self, snapshot_id, *, key):
        from corsi.kernel.state.versions import promote

        self._require_retained(snapshot_id)
        promote(self._kernel, snapshot_id, key)

    def load_record(self, key):
        return self._kernel.journal.get(key)

    def result(self, key):
        return decode(self._kernel.journal.get(key)["value"])

    def inherit(self, attempt, source, stages):
        for stage in stages:
            saved = self._kernel.journal.get(f"{source}:{stage}")
            self._kernel.journal.put(f"{attempt}:{stage}", saved)
            self._kernel._record_stage(attempt, stage, decode(saved["value"]))

    def view(self, snapshot_id):
        return self._kernel.snapshots.view(self.snapshot(snapshot_id), self._kernel.scope)

    @property
    def planning_run_id(self):
        saved = self._kernel.journal.get("branch:state")
        return saved["planning_run_id"] if saved else self.run_id

    def commit_round(self, method, index, state, snapshots, *, baseline="baseline"):
        from corsi.checkpoint.state import publish

        return publish(self._kernel, method, index, state, snapshots, baseline=baseline)

    def import_round(self, method, *, rescore=None):
        from corsi.checkpoint.state import imported

        start, state = imported(self._kernel, method)
        if state and rescore:
            plan = self._kernel.journal.get("branch:import")
            pending = set(plan["reevaluate"])
            baseline = self.evaluation_report("baseline")["snapshot_id"] if pending else None
            for snapshot_id in dict.fromkeys(state[rescore]):
                if snapshot_id not in pending or snapshot_id == baseline:
                    continue
                report = self.evaluate(f"branch:val:{snapshot_id}", snapshot_id, "val")
                if not report["complete"]:
                    raise InvalidEvaluationResult("Inherited version requires complete Validation")
        return start, state

    def inherited_metric_calls(self):
        saved = self._kernel.journal.get("branch:state")
        return saved["metric_calls"] if saved else 0

    def checkpoint(self, label):
        self._kernel.checkpoint(label)

    @event_operation
    def evaluate(self, key, snapshot_id, split, attempt=None, task_ids=None, **options):
        return self._kernel._evaluate(key, snapshot_id, split, attempt, task_ids, **options)

    @event_operation
    def evaluate_many(self, requests, *, parallelism):
        """Evaluate independent snapshots under one shared rollout capacity.

        Each request uses evaluate's identity fields (evaluation_id, snapshot_id,
        split, optional attempt/tasks_override). Existing reports/items are reused.
        """
        return self._kernel._evaluate_many(requests, parallelism=parallelism)

    def accepted_versions(self):
        return [ref["snapshot_id"] for ref in self._kernel.archive.accepted_versions()]

    def policy(self, key, spec, method, args, validate, *, stage):
        from corsi.kernel.batching import _policy

        self._kernel.active_stage = stage
        return _policy(self._kernel, key, spec, method, args, validate)

    def require_recorded_report(self, report):
        from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder

        records = EvaluationRecorder(self._kernel.archive).load(report["evaluation_id"])
        event = self._kernel.archive.evaluation(report["evaluation_id"])
        if event is not None and event["event"].get("metadata", {}).get("invocation") == "manual":
            raise InvalidEvaluationResult("Manual evaluation is not evolution decision evidence")
        if (
            not records
            or records[-1].get("kind") != "report"
            or _identity(records[-1]["report"]) != _identity(report)
        ):
            raise InvalidEvaluationResult("Decision evidence must match a recorded evaluation")

    def evaluation_report(self, evaluation_id):
        from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder

        return EvaluationRecorder(self._kernel.archive).load(evaluation_id)[-1]["report"]

    def _artifact_record(self, call_key):
        kernel = self._kernel
        for ordinal in reversed(range(kernel.config["max_retries"] + 1)):
            execution = kernel.journal.get(f"{call_key}:execution:{ordinal}")
            if execution is not None and execution["status"] == "completed":
                return kernel.archive.get(f"{call_key}:artifacts:{ordinal}")
        return None

    def _checkpoint_artifact(self, call_key, name):
        inherited = self._kernel.journal.get("branch:state")
        if inherited:
            evidence = decode(inherited["state"]).get("evidence", {})
            return evidence.get(f"{call_key}/{name}")
        return None

    def checkpoint_artifact(self, call_key, name):
        inherited = self._checkpoint_artifact(call_key, name)
        if inherited is not None:
            return inherited
        source = self._kernel.journal.get(f"call:{call_key}:identity")
        terminal = self._kernel.journal.get(f"call:{call_key}:terminal")
        if terminal is None or terminal["status"] != "completed":
            raise InvalidOperatorOutput(f"Artifact source {call_key} is not a committed successful call")
        inputs = decode(source["input"])
        return dict(
            stage=source["stage"],
            train_feedback=bool(inputs.get("full_feedback") and inputs["child_report"]["split"] == "train"),
            value=self.artifact(call_key, name, required=True),
        )

    def artifact(self, call_key, name, *, max_bytes=None, required=False, allow_rejected=False):
        import hashlib
        from pathlib import Path
        from corsi.substrate.storage._archive_storage import read_regular

        kernel = self._kernel
        inherited = self._checkpoint_artifact(call_key, name)
        if inherited is not None:
            artifact = inherited["value"]
            if max_bytes is not None and len(json.dumps(artifact).encode()) > max_bytes:
                raise InvalidOperatorOutput(f"Artifact exceeds size limit: {call_key}/{name}")
            return artifact
        if kernel.journal.get(call_key) is None:
            identity = kernel.journal.get(f"call:{call_key}:identity")
            terminal = kernel.journal.get(f"call:{call_key}:terminal")
            if not (allow_rejected and identity is not None and identity["stage"] == "diagnose"
                    and terminal is not None and terminal["status"] == "failed"
                    and terminal["error"]["category"] == "InvalidOperatorOutput"):
                raise InvalidOperatorOutput(f"Artifact source {call_key} has not been committed")
        record = self._artifact_record(call_key)
        for ref in record["event"]["artifacts"] if record is not None else ():
            if Path(ref["path"]).name != name + ".json":
                continue
            try:
                content = read_regular(kernel.archive.directory, ref["path"])
            except (OSError, ValueError) as exc:
                raise InvalidOperatorOutput(f"Artifact cannot be read: {call_key}/{name}") from exc
            if hashlib.sha256(content).hexdigest() != ref["sha256"]:
                raise InvalidOperatorOutput(f"Artifact integrity mismatch: {call_key}/{name}")
            if max_bytes is not None and len(content) > max_bytes:
                raise InvalidOperatorOutput(f"Artifact exceeds size limit: {call_key}/{name}")
            return json.loads(content)
        if required:
            raise InvalidOperatorOutput(f"Required artifact missing: {call_key}/{name}")
        return None

    def activate(self, snapshot_id, *, key):
        from corsi.kernel.state.versions import activate

        self._require_retained(snapshot_id)
        activate(self._kernel, snapshot_id, key)

    def version_state(self):
        from corsi.kernel.state.versions import version_state

        return version_state(self._kernel.archive)

    def finish_selected(self, reason, versions, selected, **fields):
        if selected is not None and selected not in versions:
            raise ValueError("Final selection must belong to the retained output versions")
        for snapshot_id in versions:
            self._require_retained(snapshot_id)
        return self._kernel._finish_selected(reason, versions, selected, **fields)

    def evaluation_refs(self, reports):
        return [
            dict(run_id=self._kernel.archive.run_id, evaluation_id=r["evaluation_id"])
            for r in reports
        ]

    def record_result(self, attempt, stage, result):
        self._kernel.journal.put(f"{attempt}:{stage}", dict(value=encode(result)))
        self._kernel._record_stage(attempt, stage, result)

    def validate_group_candidate(self, parent, candidate, role):
        from corsi.contracts.models import FileAccess, ScopeSpec
        from corsi.substrate.storage.scope_guard import ScopeGuard

        guard = ScopeGuard(ScopeSpec(editable_globs=tuple(role["editable"])))
        before, after = self.view(parent).files, self.view(candidate).files
        changed = [p for p in before.keys() | after.keys() if before.get(p) != after.get(p)]
        if any(guard.resolve(p) != FileAccess.EDITABLE for p in changed):
            raise InvalidOperatorOutput("Group candidate edited another role or task context")

    def commit_group(self, key, parent, roles, attempts):
        """Compose only formally retained role proposals, using the normal snapshot store."""
        kernel = self._kernel
        identity = dict(parent=parent, roles=roles, attempts=attempts)
        self.record(key + ":composition-input", identity)
        saved = self.load_record(key + ":composition")
        if saved is not None:
            return saved["snapshot_id"]
        chosen, owners = [], {}
        before = self.view(parent).files
        for role, attempt in zip(roles, attempts, strict=True):
            event = self.terminal(attempt)
            if event is None:
                raise ValueError("Cannot commit an unfinished group round")
            if event["status"] != "promoted":
                continue
            if event["parent"]["snapshot_id"] != parent:
                raise ValueError("Group role decision has a different frozen parent")
            candidate = event["candidate"]["snapshot_id"]
            self._require_retained(candidate)
            self.validate_group_candidate(parent, candidate, role)
            after = self.view(candidate).files
            for path in before.keys() | after.keys():
                if before.get(path) == after.get(path):
                    continue
                if path in owners:
                    raise InvalidOperatorOutput("Accepted group roles have conflicting writes")
                owners[path] = role["id"]
            chosen.append(candidate)
        snapshot = self.snapshot(parent)
        with kernel.snapshots.edit(snapshot, kernel.scope) as workspace:
            for candidate in chosen:
                after = self.view(candidate).files
                for path in before.keys() | after.keys():
                    if before.get(path) == after.get(path):
                        continue
                    if path in after:
                        workspace.write_bytes(path, after[path])
                    else:
                        workspace.delete(path)
            result = kernel.snapshots.create_candidate(
                snapshot,
                workspace,
                validate=kernel._validate_candidate_resources
                if kernel.validate_candidate
                else None,
            )
        composed = parent if result.snapshot is None else result.snapshot.snapshot_id
        if composed != parent:
            attempt = key + "-commit"
            self.start(attempt)
            kernel.journal.event(
                attempt + ":snapshot",
                "snapshot_recorded",
                attempt_id=attempt,
                snapshot=kernel._ref(composed),
            )
            # A retained composition is not a newly scored global winner.
            kernel._terminal(
                attempt,
                "updated",
                "Composed independently accepted group roles",
                parent=parent,
                candidate=composed,
            )
        self.record(
            key + ":composition", dict(snapshot_id=composed, accepted=chosen, owners=owners)
        )
        self.checkpoint("group:lineup-committed")
        return composed


