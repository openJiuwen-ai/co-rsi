# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Persist completed fixture facts without dispatching their producers."""

import time
from dataclasses import asdict

from corsi.contracts.evaluation import validate_report
from corsi.kernel import assembly
from corsi.kernel.evaluation.managed import ManagedEvaluation
from corsi.kernel.execution.supervisor import decode, encode
from corsi.kernel.state.journal import Journal
from corsi.orchestration.runtime import _identity
from corsi.run.run_format import publish
from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder
from corsi.substrate.evaluation.evaluator import Evaluator
from corsi.substrate.evaluation.evaluator import _identity as evaluation_identity
from corsi.substrate.storage.archive import Archive
from corsi.substrate.storage.snapshot_store import SnapshotStore


def prepare_archive(directory, checked, run_id, benchmark, tasks, *, public_inputs=None):
    directory.mkdir()
    publish(directory)
    config = checked.config
    root = assembly._source_snapshot(config["target"])
    store = SnapshotStore(directory, assembly._rules(config["target"]))
    store.save(root)
    archive = Archive(directory, run_id, snapshots={run_id: store})
    records = Journal(archive)
    now = time.time()
    from corsi.orchestration.assembly import operator_slots

    _, fixed = operator_slots(config["orchestrator"]["use"])
    extra = {"fixed_operator_stages": sorted(fixed)} if fixed else {}
    records.put(
        "recipe:identity",
        dict(
            config=config,
            implementations=checked.implementations,
            run_id=run_id,
            expected_root=root.snapshot_id,
            started_at=now,
            deadline=now + config["loop"]["total_timeout"],
            **extra,
        ),
    )
    records.put("recipe:root", {"root_id": root.snapshot_id})
    public = archive.write_json_artifact("preparation/public/input.json", {"value": 1})
    private = archive.write_json_artifact("preparation/private/answer.json", {"answer": 1})
    records.put(
        "recipe:benchmark",
        dict(
            schema_version=1,
            tasks=[
                dict(
                    task_id=task,
                    split=split,
                    content_id=content,
                    public_input=(public_inputs or {}).get(task, {"data": public}),
                )
                for task, split, content in tasks
            ],
            public_artifacts=[public],
            private_artifacts=[private],
            conditions=dict(
                grader_id=benchmark.grader_id,
                runtime_id=benchmark.runtime_id,
                metrics=benchmark.metrics,
                failure_scores=benchmark.failure_scores,
                execution={},
                grading={"answer": private},
            ),
        ),
    )


def save_call(
    runtime, attempt, stage, inputs, value=None, *, indexed=True, terminal=True, logical_value=None, adapt_inputs=None
):
    kernel = runtime._kernel
    records = kernel.journal
    key = f"{attempt}:{stage}"
    identity = dict(
        stage=stage,
        role=stage,
        input=_identity(inputs),
        implementation=kernel.config["operators"][stage],
    )
    if adapt_inputs is not None:
        identity["input_adapter"] = f"{adapt_inputs.__module__}.{adapt_inputs.__qualname__}"
    records.put(f"call:{key}:identity", identity)
    records.put(f"call:{key}:attempt", {"attempt_id": attempt})
    if value is None:
        return
    if indexed:
        runtime.record_result(attempt, stage, value)
    else:
        records.put(key, {"value": encode(value)})
    if terminal:
        output = value if logical_value is None else logical_value
        value = records.put(f"call:{key}:terminal", dict(status="completed", value=encode(output)))
        runtime._record_call(getattr(runtime.operators, stage), attempt, key, value)


def save_evaluation(kernel, key, snapshot, split, scores, *, attempt=None, deadline=None):
    identity = kernel.journal.get("recipe:identity")
    options = decode(kernel.config["evaluation_options"])
    calls = ManagedEvaluation(kernel.executor, kernel.target, kernel.benchmark)
    evaluator = Evaluator(kernel.tasks, calls.target, calls.benchmark, lambda _: None)
    conditions = evaluator.conditions(
        split,
        task_ids=tuple(scores) if split == "train" else None,
        repetitions=options["repetitions"],
        seed=options.get("seed"),
        execution_timeout=options["execution_timeout"],
        grading_timeout=options["grading_timeout"],
    )
    now = identity["started_at"]
    total = options["total_timeout"]
    run_deadline = deadline if deadline is not None else identity["deadline"]
    plan = dict(
        run_id=kernel.archive.run_id,
        evaluation_id=key,
        snapshot_id=snapshot,
        attempt_id=attempt,
        split=split,
        conditions=conditions,
        conditions_id=evaluation_identity(conditions),
        recovery=asdict(options["recovery"]),
        total_timeout=total,
        started_at=now,
        run_deadline=run_deadline,
        deadline_epoch=min(run_deadline, now + total) if total else run_deadline,
    )
    count = len(scores)
    report = dict(
        plan,
        complete=True,
        coverage=1.0,
        planned=count,
        valid=count,
        denominator=count,
        errors=0,
        cancelled=0,
        not_started=0,
        failure_scored=0,
        missing_policy="failure_score",
        metrics={name: sum(row[name] for row in scores.values()) / count for name in conditions["metrics"]},
        items=[
            dict(
                task_id=task,
                snapshot_id=snapshot,
                repetition=0,
                scores=score,
                status="graded",
                score_source="graded",
                calls=[],
            )
            for task, score in scores.items()
        ],
    )
    validate_report(report)
    recorder = EvaluationRecorder(kernel.archive)
    recorder(dict(kind="plan", **plan))
    recorder(dict(kind="report", report=report))
    return report


def resolve_fixture(config, root, monkeypatch):
    """Apply trusted fixture component checks without starting workers."""
    from corsi.kernel import recipe
    from corsi.kernel.execution import preflight

    class LocalComponentChecks(recipe.ProcessExecutor):
        def execute(self, execution_id, operator, method, args, *, timeout, cancelled):
            assert operator == dict(module=recipe.__name__, name="ComponentCheck")
            assert method == "check" and not cancelled()
            return dict(status="completed", value=encode(recipe.ComponentCheck().check(*args)))

    with monkeypatch.context() as patch:
        patch.setattr(preflight, "scope_self_check", lambda *, cancelled: None)
        patch.setattr(recipe, "ProcessExecutor", LocalComponentChecks)
        return recipe.normalize_recipe(config, base_dir=root)
