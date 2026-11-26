# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Recipe-driven initialization and recovery under one run owner."""

import copy
import hashlib
import importlib
import json
import math
import os
import time
import uuid
from pathlib import Path

from corsi.contracts.models import ScopeSpec
from corsi.kernel.execution.supervisor import ExecutionFailed, ProcessExecutor, decode
from corsi.kernel.state.journal import Journal
from corsi.kernel.component_identity import recipe_identity
from corsi.substrate.configuration import json_copy
from corsi.substrate.evaluation.evaluator import Recovery, Task
from corsi.substrate.metering.llm_meter import UsageMeter, UsageRecorder
from corsi.substrate.metering.pricing import PriceCatalog
from corsi.substrate.preparation import PreparationContext
from corsi.substrate.storage._archive_storage import (
    artifact_digest,
    durable_publish,
    encode_json,
    read_regular,
)
from corsi.substrate.storage.archive import Archive
from corsi.substrate.storage.scope_guard import _compile
from corsi.substrate.storage.snapshot_store import (
    FileRules,
    SnapshotStore,
    _read_file,
    build_snapshot,
)
from corsi.substrate.telemetry.runtime_logging import emit, run_log_scope

from .recipe import normalize_recipe
from .runtime import Kernel


class RunConflict(ValueError):
    """The requested inputs do not describe the saved run."""


class RunBusy(RuntimeError):
    """Another scheduler owns this run."""


def _rules(target):
    include = tuple(_compile(p) for p in target["include"])
    exclude = tuple(_compile(p) for p in target["exclude"])
    return FileRules(
        lambda p: any(rule.fullmatch(p) for rule in include),
        "recipe.target",
        lambda p: any(rule.fullmatch(p) for rule in exclude),
    )


def _source_snapshot(target):
    source, rules = Path(target["source"]), _rules(target)
    if not source.is_dir():
        raise RunConflict("Missing target.source directory")
    contents = {}
    for directory, directories, names in os.walk(source, followlinks=False):
        relative = Path(directory).relative_to(source)
        directories[:] = [
            name
            for name in directories
            if not rules.excludes((relative / name).as_posix(), directory=True)
        ]
        for name in [*names, *(d for d in directories if (Path(directory) / d).is_symlink())]:
            path = (relative / name).as_posix()
            if rules.managed(path) and not rules.excludes(path):
                contents[path] = _read_file(source, path)
    if not contents:
        raise RunConflict("target.include selects no initial files")
    return build_snapshot(contents)


class PreparationCall:
    def capture(self, directory, target, expected_root):
        snapshot = _source_snapshot(target)
        if snapshot.snapshot_id != expected_root:
            raise RunConflict("Initial managed assets changed before capture completed")
        store = SnapshotStore(Path(directory), _rules(target))
        store.save(snapshot)
        return dict(root_id=snapshot.snapshot_id)

    def prepare(self, reference, context):
        cls = importlib.import_module(reference["module"])
        for part in reference["name"].split("."):
            cls = getattr(cls, part)
        return json_copy(cls.prepare(reference["config"], PreparationContext(**context)))


def _check_artifacts(directory, references):
    if not isinstance(references, list):
        raise RunConflict("Expected an artifact list")
    indexed = {}
    for ref in references:
        if not isinstance(ref, dict) or set(ref) != {"path", "sha256"}:
            raise RunConflict("Invalid prepared artifact reference")
        if artifact_digest(directory, ref["path"]) != ref["sha256"]:
            raise RunConflict("Prepared artifact digest changed")
        if ref["path"] in indexed and indexed[ref["path"]] != ref:
            raise RunConflict("Conflicting prepared artifact references")
        indexed[ref["path"]] = ref
    return indexed


def _validate_prepared(value, directory, config):
    expected = {"schema_version", "tasks", "public_artifacts", "private_artifacts", "conditions"}
    if (
        not isinstance(value, dict)
        or set(value) != expected
        or type(value["schema_version"]) is not int
        or value["schema_version"] != 1
    ):
        raise RunConflict("Invalid prepared benchmark schema")
    public = _check_artifacts(directory, value["public_artifacts"])
    private = _check_artifacts(directory, value["private_artifacts"])
    if public.keys() & private.keys():
        raise RunConflict("Prepared resources cannot be both public and private")

    def public_references(obj):
        if isinstance(obj, dict):
            if set(obj) == {"path", "sha256"} and public.get(obj["path"]) != obj:
                raise RunConflict("Task refers to an undeclared public resource")
            for item in obj.values():
                public_references(item)
        elif isinstance(obj, list):
            for item in obj:
                public_references(item)

    tasks, ids = [], set()
    for raw in value["tasks"]:
        task = Task(**raw)
        if not task.task_id or not isinstance(task.task_id, str) or task.task_id in ids:
            raise RunConflict("Prepared task IDs must be unique nonempty strings")
        if (
            not isinstance(task.content_id, str)
            or not task.content_id
            or task.split not in ("train", "val", "test")
        ):
            raise RunConflict("Invalid task content identity or split")
        if (
            type(task.repetition) is not int
            or task.repetition != 0
            or not isinstance(task.public_input, dict)
        ):
            raise RunConflict("Invalid initial task input or repetition")
        if task.seed is not None and type(task.seed) is not int:
            raise RunConflict("Invalid task seed")
        public_references(task.public_input)
        tasks.append(task)
        ids.add(task.task_id)
    splits = {task.split for task in tasks}
    searching = bool(config["loop"]["max_attempts"])
    if (searching and not {"train", "val"} <= splits) or (
        not searching and "val" not in splits and splits != {"test"}
    ):
        raise RunConflict("Prepared benchmark lacks required task splits")
    conditions = value["conditions"]
    if not isinstance(conditions, dict) or set(conditions) != {
        "grader_id",
        "runtime_id",
        "metrics",
        "failure_scores",
        "execution",
        "grading",
    }:
        raise RunConflict("Invalid preparation conditions")
    for key in ("grader_id", "runtime_id"):
        if not isinstance(conditions[key], str) or not conditions[key]:
            raise RunConflict("Missing benchmark condition: " + key)
    for key in ("execution", "grading", "metrics"):
        if not isinstance(conditions[key], dict):
            raise RunConflict("Expected a condition mapping: " + key)
    metrics = conditions["metrics"]
    if not metrics or any(
        not isinstance(key, str)
        or not key
        or not isinstance(definition, dict)
        or definition.get("direction") not in ("minimize", "maximize")
        or not definition.get("unit")
        or not definition.get("aggregation")
        for key, definition in metrics.items()
    ):
        raise RunConflict("Invalid prepared metric definitions")
    failures = conditions["failure_scores"]
    if failures is not None and (
        not isinstance(failures, dict)
        or set(failures) != set(metrics)
        or any(type(v) not in (int, float) or not math.isfinite(v) for v in failures.values())
    ):
        raise RunConflict("Invalid prepared failure scores")
    if config["evaluation"]["primary_metric"] not in conditions["metrics"]:
        raise RunConflict("evaluation.primary_metric is not declared by Benchmark")
    return tuple(tasks)


def _invoke(
    journal,
    executor,
    key,
    method,
    args,
    identity,
    *,
    retry_safe,
    validate=lambda value: None,
    cancelled=lambda: False,
):
    committed = journal.get(key)
    if committed is not None:
        emit("preparation_reused", stage=key)
        return committed
    loop = identity["config"]["loop"]
    for ordinal in range(loop["max_retries"] + 1):
        if cancelled():
            raise InterruptedError("Preparation cancelled")
        execution_id = f"{identity['run_id']}:{key}:{ordinal}"
        start_key = f"{key}:execution:{ordinal}"
        started = journal.get(start_key)
        result = executor.recover(execution_id) if started else None
        if result is None:
            deadline = identity["deadline"]
            if deadline is not None and time.time() >= deadline:
                raise TimeoutError("Run deadline reached during preparation")
            if started is None:
                call_deadline = min(time.time() + loop["stage_timeout"], deadline or float("inf"))
                arguments = copy.deepcopy(args)
                if method == "prepare":
                    arguments[1].update(execution_id=execution_id, deadline=call_deadline)
                started = journal.put(start_key, dict(args=arguments, deadline=call_deadline))
            result = executor.execute(
                execution_id,
                dict(module=__name__, name="PreparationCall", retry_safe=retry_safe),
                method,
                started["args"],
                timeout=loop["stage_timeout"],
                deadline=started["deadline"],
                cancelled=cancelled,
            )
        result_key = f"{key}:result:{ordinal}"
        old_result = journal.get(result_key)
        if old_result is not None:
            result = old_result
        else:
            journal.put(result_key, result)
        if result["status"] == "completed":
            value = decode(result["value"])
            if key == "recipe:benchmark":
                from corsi.compatibility import record as canonical

                value = canonical(value)
            validate(value)
            saved = journal.put(key, value)
            emit("preparation_committed", stage=key, execution_id=execution_id)
            return saved
        if result.get("cancelled") and cancelled():
            raise InterruptedError("Preparation cancelled after worker termination")
        retryable = result.get("retryable") or result.get("cancelled")
        if not retry_safe or not retryable or ordinal == loop["max_retries"]:
            raise ExecutionFailed(result)
        recovery_key = f"{key}:recovery:{ordinal}"
        if (
            journal.get(recovery_key) is None
            and journal.get(f"{key}:execution:{ordinal + 1}") is None
        ):
            journal.put(
                recovery_key,
                dict(
                    previous_execution_id=execution_id,
                    next_ordinal=ordinal + 1,
                    reason=result.get("reason"),
                    decided_at=time.time(),
                ),
            )
        emit("preparation_retry", stage=key, execution_id=execution_id, next_ordinal=ordinal + 1)
    raise RuntimeError("Preparation exhausted without a result")


def _behavior(config):
    result = copy.deepcopy(config)
    result.pop("name", None)
    result.pop("observability", None)
    if result.get("loop", {}).get("concurrency") is not None:
        from corsi.substrate.configuration import concurrency_options

        result["loop"]["concurrency"] = concurrency_options(result["loop"]["concurrency"])
        if result["loop"]["concurrency"] == dict(max_operator_calls=1, max_active_workers=1):
            result["loop"].pop("concurrency")
    return result


def _differences(a, b, prefix=""):
    if isinstance(a, dict) and isinstance(b, dict):
        return [
            path
            for key in sorted(a.keys() | b.keys())
            for path in _differences(a.get(key), b.get(key), f"{prefix}.{key}".strip("."))
        ]
    return [] if a == b else [prefix]


def _identity_path():
    return f"runtime/{hashlib.sha256(b'recipe:identity').hexdigest()}.json"


class PreparedRun:
    def __init__(self, kernel, root, identity):
        self._kernel, self._root, self._identity = kernel, root, identity
        self._active = True

    @property
    def run_id(self):
        return self._kernel.archive.run_id

    @property
    def root_id(self):
        return self._root.snapshot_id

    @property
    def directory(self):
        return self._kernel.archive.directory

    def _check(self):
        if not self._active:
            raise RuntimeError("Run context is closed")

    @property
    def orchestrator_use(self):
        return self._identity["config"]["orchestrator"]["use"]

    def run(self):
        self._check()
        flow = self._identity["config"]["orchestrator"]
        train_only = flow["use"] == "ahe" or (
            flow["use"] == "ace" and flow["config"]["mode"] == "online"
        )
        required_split = "train" if train_only else "val"
        if not any(task.split == required_split for task in self._kernel.tasks):
            raise ValueError(
                f"Evolution requires {required_split} tasks; Test-only runs require evaluate_frozen()"
            )
        return self._kernel._run_owned(self._root, initialization=self._identity)

    def evaluate_frozen(self):
        """Evaluate only this run's frozen root on Test, without evolution."""
        self._check()
        return self._kernel.evaluate_frozen_owned(self._root, initialization=self._identity)

    def evaluate(self, snapshot_id, split, *, evaluation_id):
        self._check()
        from corsi.compatibility import SPLITS

        split = SPLITS.get(split, split)
        if split == "val" and not any(task.split == "val" for task in self._kernel.tasks):
            raise ValueError("Prepared benchmark has no Validation tasks")
        return self._kernel.evaluate_owned(
            snapshot_id, split, evaluation_id=evaluation_id, initialization=self._identity
        )

    def candidates(self, *, scope="all", anchor=None, status=None):
        """Read the committed attempt tree without running targets or models."""
        self._check()
        from corsi.kernel.state.candidates import CandidateTree

        return CandidateTree(self._kernel.archive).query(scope=scope, anchor=anchor, status=status)

    def version_state(self):
        self._check()
        from corsi.kernel.state.versions import version_state

        return version_state(self._kernel.archive)

    def evolution_tree(self, *, committed_only=True):
        """Public ancestry and exploration metrics, including existing serial runs."""
        self._check()
        from corsi.kernel.state.candidates import CandidateTree
        return CandidateTree(self._kernel.archive).summary(
            primary_metric=self._kernel.config["primary_metric"],
            eligible_ids=self.version_state()["population"], committed_only=committed_only)

    def audit(self, snapshot_id, *, evaluation_id="test-audit"):
        self._check()
        if not any(task.split == "test" for task in self._kernel.tasks):
            return dict(status="not_started", reason="no_test_tasks")
        return self._kernel._audit_owned(snapshot_id, evaluation_id=evaluation_id)


def _assemble(
    directory, recipe, *, resume, cancelled=lambda: False, log_stack, validated=None,
    execution_environment=None,
):
    identity_file = directory / _identity_path()
    identity = (
        json.loads(read_regular(directory, _identity_path())) if identity_file.exists() else None
    )
    from corsi.compatibility import record as canonical

    if identity is not None:
        identity = recipe_identity(canonical(identity))
    if identity is not None and not resume:
        raise RunConflict("Run already exists; use resume_run")
    if identity is None:
        if recipe is None:
            raise RunConflict("Recipe is required to complete initial identity capture")
        if any(
            p.name not in ("run.lock", "runtime", "run-format.json") for p in directory.iterdir()
        ):
            raise RunConflict("Directory contains content without a Recipe run identity")
        pending = directory / "runtime"
        if pending.exists() and any(
            not p.name.startswith(".archive-") or not p.is_file() for p in pending.iterdir()
        ):
            raise RunConflict("Unrecognized initialization artifacts")
        config = json.loads(json.dumps(recipe.config, sort_keys=True))
        current = (
            validated
            if validated is not None
            else normalize_recipe(config, base_dir=directory, frozen=True)
        )
        differences = _differences(
            recipe.implementations, current.implementations, "implementations"
        )
        if differences:
            raise RunConflict(
                "Selected implementation changed since loading: " + ", ".join(differences)
            )
        started = time.time()
        identity = dict(
            run_id=f"corsi-{uuid.uuid4().hex}",
            config=config,
            implementations=recipe.implementations,
            started_at=started,
            deadline=started + config["loop"]["total_timeout"]
            if config["loop"]["total_timeout"]
            else None,
            expected_root=_source_snapshot(config["target"]).snapshot_id,
        )
        from corsi.orchestration.assembly import operator_slots

        _, fixed = operator_slots(config["orchestrator"]["use"])
        if fixed:
            identity["fixed_operator_stages"] = sorted(fixed)
        pending.mkdir(exist_ok=True)
        durable_publish(identity_file, encode_json(identity))
    else:
        config = copy.deepcopy(identity["config"])
        if recipe is not None:
            if "observability" in recipe.config:
                config["observability"] = recipe.config["observability"]
            else:
                config.pop("observability", None)
        current = (
            validated
            if validated is not None
            else normalize_recipe(config, base_dir=directory, frozen=True)
        )
        differences = _differences(
            identity["implementations"], current.implementations, "implementations"
        )
        if recipe is not None:
            differences.extend(_differences(_behavior(config), _behavior(recipe.config)))
            differences.extend(
                _differences(identity["implementations"], recipe.implementations, "implementations")
            )
        if differences:
            raise RunConflict("Run identity changed: " + ", ".join(sorted(set(differences))))
    if resume and execution_environment is not None:
        log_stack.enter_context(execution_environment(current.config))
    store = SnapshotStore(directory, _rules(config["target"]))
    archive = Archive(directory, identity["run_id"], snapshots={identity["run_id"]: store})
    from corsi.substrate.storage.run_events import RunEvents, event_scope

    options = {k: v for k, v in config.get("observability", {}).items() if k != "log_level"}
    events = RunEvents(archive, observation_options=options)
    log_stack.callback(events.close)
    log_stack.enter_context(event_scope(events))
    log_stack.enter_context(run_log_scope(directory, identity["run_id"], config=config))
    emit("initialization_entered", resumed=resume)
    journal = Journal(archive)
    journal.put("recipe:identity", identity)
    executor = ProcessExecutor(directory / "executions", events=events)
    executor.reconcile()
    root_info = _invoke(
        journal,
        executor,
        "recipe:root",
        "capture",
        [str(directory), config["target"], identity["expected_root"]],
        identity,
        retry_safe=True,
        cancelled=cancelled,
    )
    root = store.load(root_info["root_id"])
    benchmark = _invoke(
        journal,
        executor,
        "recipe:benchmark",
        "prepare",
        [
            config["evaluation"]["benchmark"],
            dict(directory=str(directory), run_id=identity["run_id"]),
        ],
        identity,
        retry_safe=identity["implementations"]["evaluation.benchmark"]["retry_safe"],
        validate=lambda value: _validate_prepared(value, directory, config),
        cancelled=cancelled,
    )
    benchmark = json.loads(json.dumps(benchmark, sort_keys=True))
    tasks = _validate_prepared(benchmark, directory, config)
    pricing = journal.get("recipe:pricing")
    if pricing is None:
        captured = directory / "preparation/prices.yaml"
        captured_path = captured.relative_to(directory).as_posix()
        if captured.exists():
            artifact = dict(path=captured_path, sha256=artifact_digest(directory, captured_path))
        else:
            source = config["loop"]["budget"]["price_file"]
            catalog = PriceCatalog(source)
            artifact = archive.write_artifact(captured_path, catalog.read_bytes())
        pricing = journal.put("recipe:pricing", artifact)
    _check_artifacts(directory, [pricing])
    budget = dict(config["loop"]["budget"], price_file=str(directory / pricing["path"]))
    meter = UsageMeter(identity["run_id"], UsageRecorder(archive), **budget)
    # Validate even unused price rows once; resume uses the captured bytes.
    meter.prices.get(("", ""))

    def bound(reference, path, runtime=None):
        result = dict(reference, retry_safe=identity["implementations"][path]["retry_safe"])
        if runtime is not None:
            result["runtime"] = runtime
        return result

    from corsi.kernel.evaluation.managed import changed_preparation, construct, recipe_bindings

    target, grader = recipe_bindings(config, benchmark, directory, identity["run_id"], root.snapshot_id)
    target["retry_safe"] = identity["implementations"]["target.adapter"]["retry_safe"]
    grader["retry_safe"] = identity["implementations"]["evaluation.benchmark"]["retry_safe"]
    benchmark_runtime = grader["runtime"]
    target_instance = construct(target)
    benchmark_instance = construct(grader)
    policy = journal.get("recipe:cost-policy")
    if policy is None:
        reason = None
        if meter.cost_limit is not None and meter.cost_basis == "estimate":
            models = []
            from corsi.substrate.configuration import active_reference

            for path, model_config in (
                ("worker", config.get("worker")),
                ("experience.model", (config.get("experience") or {}).get("model")),
            ):
                if model_config and active_reference(config, path):
                    models.append((model_config["provider"], model_config["model_name"]))
            for component in (target_instance, benchmark_instance):
                if getattr(component, "metering", "none") != "none":
                    models.append(
                        (
                            getattr(component, "usage_provider", ""),
                            getattr(component, "usage_model", ""),
                        )
                    )
            if not models:
                reason = "No priced model identity is declared"
            for model_identity in models:
                price = meter.prices.get(model_identity)
                if price is None or price["currency"] != meter.currency:
                    reason = "Required model price or budget currency is unavailable"
                    break
                rates = price.get("tiers", [price])
                if any(
                    row[key] is None
                    for row in rates
                    for key in ("ordinary_input", "cache_read", "cache_write", "output_tokens")
                ):
                    reason = "Required token price categories are incomplete"
                    break
        policy = journal.put("recipe:cost-policy", dict(cost_limit_ignored_reason=reason))
    if policy["cost_limit_ignored_reason"]:
        meter = UsageMeter(identity["run_id"], UsageRecorder(archive), **budget, **policy)
    changed = changed_preparation(benchmark_instance, benchmark)
    if changed is not None:
        raise RunConflict("Prepared benchmark condition changed: " + changed)
    if archive.get("runtime:branch:state"):
        from corsi.checkpoint.state import validate_imported_reports

        validate_imported_reports(archive, tasks, target_instance, benchmark_instance, config["evaluation"])
    evaluation = {
        k: v
        for k, v in config["evaluation"].items()
        if k not in ("benchmark", "primary_metric", "pairwise")
    }
    pairwise = None
    if config["evaluation"].get("pairwise"):
        # The pairwise evaluator shares the benchmark's runtime and sees its (normalized) config.
        pairwise = bound(
            config["evaluation"]["pairwise"],
            "evaluation.pairwise",
            dict(benchmark_runtime, benchmark_config=grader.get("config", {})),
        )
        construct(pairwise)
    journal.put(
        "recipe:prepared",
        dict(
            root_id=root.snapshot_id,
            benchmark_key="recipe:benchmark",
            identity_key="recipe:identity",
            pricing=pricing,
            evaluation=evaluation,
        ),
    )
    evaluation["recovery"] = Recovery(**evaluation["recovery"])
    loop = {k: v for k, v in config["loop"].items() if k != "budget"}
    experience = config.get("experience")
    if experience:
        experience = dict(experience, operator=bound(experience["operator"], "experience.operator"))
    flow = config["orchestrator"]
    flow_kind, flow_options = flow["use"], dict(flow["config"])
    if "score" in flow["operators"]:
        flow_options["score"] = bound(flow["operators"]["score"], "orchestrator.operators.score")
    kernel = Kernel(
        archive,
        store,
        {
            k: bound(v, f"orchestrator.operators.{k}")
            for k, v in flow["operators"].items()
            if k != "score"
        },
        target,
        grader,
        tasks,
        scope=ScopeSpec(
            config["scope"]["editable"], config["scope"]["readonly"], config["scope"]["no_access"]
        ),
        implementation_id="recipe-v1",
        primary_metric=config["evaluation"]["primary_metric"],
        evaluation_options=evaluation,
        meter=meter,
        model=config["worker"],
        experience=experience,
        orchestrator=dict(use=flow_kind, config=flow_options),
        **({"pairwise": pairwise} if pairwise is not None else {}),
        cancelled=cancelled,
        events=events,
        validate_candidate=getattr(target_instance, "validate_candidate", None),
        **loop,
    )
    kernel.observation_options = config.get("observability", {})
    journal.event(
        "root-snapshot",
        "snapshot_recorded",
        snapshot=dict(run_id=identity["run_id"], snapshot_id=root.snapshot_id),
    )
    return PreparedRun(kernel, root, identity)


# Keep the established assembly API for Python callers.
from corsi.run.run_format import create_run, open_preflighted_run, resume_run
