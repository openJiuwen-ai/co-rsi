"""Generate a bounded spectator artifact, separate from scored evaluations.

Uses an immutable recorded snapshot and the task's declared Game implementation.
It never changes candidate selection or publishes a Train/Valid/Test score.
"""

import argparse
import hashlib
import importlib
import json
import secrets
import sys
import uuid
from pathlib import Path

from corsi.contracts.benchmark import AdapterError, Task
from corsi.contracts.validation import InvalidEvaluationResult
from corsi.substrate.metering.llm_meter import BudgetExhausted, CallContext
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from corsi.substrate.telemetry.runtime_logging import progress_logger


def managed_showcase(runtime, snapshot, key, players):
    """Schedule an unranked spectator match through the managed Target."""
    task = next(task for task in runtime.tasks if task.split == "train")
    saved = runtime.load_record(key + ":showcase-seed")
    if saved is None:
        excluded = {task.public_input.get("seed") for task in runtime.tasks}
        seed = secrets.randbelow(2**31 - 1) + 1
        while seed in excluded:
            seed = secrets.randbelow(2**31 - 1) + 1
        saved = runtime.record(key + ":showcase-seed", dict(seed=seed))
    seed = saved["seed"]
    group = dict(seed=0, order=players, round=key)
    content = hashlib.sha256(json.dumps([task.content_id, group, seed], sort_keys=True).encode()).hexdigest()
    witness = Task(
        task.task_id + "@showcase",
        content,
        "train",
        dict(task.public_input, seed=seed, optimization_group=group, evaluation_purpose="showcase"),
        seed=seed,
    )
    runtime.execute_showcase(key + ":showcase", snapshot, witness)


def execute_managed(kernel, key, snapshot, task):
    from corsi.kernel.evaluation.managed import ManagedEvaluation
    from corsi.kernel.execution.supervisor import decode
    from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder
    from corsi.substrate.evaluation.evaluator import (
        _billing_receipt,
        _execution_result,
        _validate_execution_artifacts,
    )

    committed = kernel.journal.get(key + ":result")
    if committed is not None:
        if committed["snapshot_id"] != snapshot or committed["content_id"] != task.content_id:
            raise ValueError("Showcase conflicts with the committed result")
        return
    # Archives from the earlier managed showcase kept their receipt as an evaluation.
    old = kernel.archive.evaluation(key)
    if old is not None:
        event = old["event"]
        if event.get("metadata", {}).get("invocation") != "manual" and event["conditions"]["task_ids"] == [
            task.task_id
        ]:
            report = EvaluationRecorder(kernel.archive).load(key)[-1]["report"]
            if report["snapshot_id"] != snapshot or not report["complete"]:
                raise InvalidEvaluationResult("Archived showcase did not finish completely")
            if report["conditions"]["tasks"] != [[task.task_id, task.content_id]] or any(
                item["status"] != "graded" for item in report["items"]
            ):
                raise InvalidEvaluationResult("Archived showcase did not finish completely")
            return

    calls = ManagedEvaluation(kernel.executor, kernel.target, kernel.benchmark, kernel.cancelled)
    options = decode(kernel.config["evaluation_options"])
    timeout = options.get("execution_timeout") or calls.target.execution_timeout
    if options.get("total_timeout") is not None:
        timeout = min(timeout, options["total_timeout"])
    execution_id = "spectator:" + hashlib.sha256(key.encode()).hexdigest()
    if kernel.executor.recover(execution_id) is None:
        stop = kernel.stop_reason()
    else:
        stop = None
    if stop:
        raise BudgetExhausted(stop)
    result, error = {}, None
    try:
        result = calls.run("execute", task, None, snapshot, timeout, execution_id, deadline=kernel.deadline)
        evidence = _execution_result(result, task, snapshot, calls.target)
        _validate_execution_artifacts(kernel.archive.directory, evidence["artifacts"])
    except (OSError, ValueError) as exc:
        error = exc
    except AdapterError as exc:
        result = exc.facts
        error = exc
    usage, _ = _billing_receipt(result.get("token_usage"))
    kernel.meter.record(
        execution_id,
        CallContext(
            kernel.archive.run_id,
            "target_usage",
            "execute",
            evaluation_id=key,
            snapshot_id=snapshot,
            task_id=task.task_id,
        ),
        usage.get("usage"),
        provider=usage.get("provider", getattr(calls.target, "usage_provider", "")),
        model=usage.get("model", getattr(calls.target, "usage_model", "")),
        granularity=usage.get("granularity", "aggregate"),
        call_count=usage.get("call_count"),
        scope_id=usage.get("scope_id"),
        normalization=usage.get("normalization"),
        complete=usage.get("complete", True),
        metering=getattr(calls.target, "metering", "none"),
    )
    if error is not None or result.get("status") != "completed":
        raise InvalidEvaluationResult("Selected lineup showcase did not finish completely") from error
    output = result["output"]
    rollout = output.get("rollout") if isinstance(output, dict) else None
    kernel.journal.put(
        key + ":result",
        dict(snapshot_id=snapshot, content_id=task.content_id, execution_id=execution_id, rollout=rollout),
    )


def selected_snapshot(directory):
    selected = None
    for line in (directory / "archive.jsonl").read_text(encoding="utf-8").splitlines():
        event = json.loads(line)["event"]
        if event["kind"] == "attempt_finished" and event.get("status") == "updated":
            selected = event.get("candidate", {}).get("snapshot_id") or selected
        if event.get("metadata", {}).get("key") == "run:finished":
            value = json.loads((directory / event["artifacts"][0]["path"]).read_bytes())
            selected = value.get("selected_version") or selected
    if not selected:
        raise ValueError("No selected version has been published yet")
    return selected


def create(directory, snapshot=None, *, excluded_seeds=(), rules=None, reuse=False):
    """Publish one new random-seed replay; failures leave no complete artifact."""
    directory = Path(directory).resolve()
    config = {}
    for line in (directory / "archive.jsonl").read_text(encoding="utf-8").splitlines():
        event = json.loads(line)["event"]
        if event.get("metadata", {}).get("key") == "recipe:identity":
            identity = json.loads((directory / event["artifacts"][0]["path"]).read_bytes())
            config = identity["config"]
            break
    if rules is None:
        rules = config.get("target", {}).get("adapter", {}).get("config", {})
    snapshot = snapshot or selected_snapshot(directory)
    store = SnapshotStore(directory, FileRules(lambda _: True, "spectator-showcase"), create=False)
    frozen = store.load(snapshot)
    if reuse:
        for path in sorted(
            (directory / "game-rollouts" / snapshot).glob("*/manifest.json"),
            key=lambda p: p.stat().st_mtime_ns,
            reverse=True,
        ):
            value = json.loads(path.read_bytes())
            if value.get("complete") is True and value.get("purpose") == "showcase":
                return dict(snapshot_id=snapshot, seed=value["seed"], manifest=str(path), purpose="showcase")
    excluded = {17, 101, 211, 307, 1009, *excluded_seeds}
    for seeds in config.get("evaluation", {}).get("benchmark", {}).get("config", {}).get("seed_sets", {}).values():
        excluded.update(seeds)
    for manifest in (directory / "game-rollouts").glob("*/*/manifest.json"):
        try:
            excluded.add(json.loads(manifest.read_bytes()).get("seed"))
        except (OSError, ValueError):
            continue
    seed = secrets.randbelow(2**31 - 1) + 1
    while seed in excluded:
        seed = secrets.randbelow(2**31 - 1) + 1
    evidence = directory / "showcase-evidence" / uuid.uuid4().hex
    with store.materialize(frozen) as workspace:
        descriptor = json.loads((workspace / "context/game.json").read_bytes())
        module, name = descriptor["implementation"].split(":")
        game = getattr(importlib.import_module(module), name)()
        if game.requires_managed_model_calls(rules or {}):
            raise ValueError("Model-driven showcases must use managed orchestrator showcase calls")
        result = game.run(
            workspace, evidence, dict(seed=seed, rules=rules or {}, evaluation_purpose="showcase"), rules or {}
        )
        if result.get("complete") is not True or result.get("invalid"):
            raise ValueError("Incomplete showcase")
        manifest = directory / game.publish(
            result, evidence, directory, snapshot, "independent-showcase", workspace=workspace, purpose="showcase"
        )
    value = json.loads(manifest.read_bytes())
    return dict(snapshot_id=snapshot, seed=value["seed"], manifest=str(manifest), purpose="showcase")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--snapshot")
    args = parser.parse_args()
    progress_logger(__name__, sys.stdout).info("%s", json.dumps(create(args.run_dir, args.snapshot)))


if __name__ == "__main__":
    main()
