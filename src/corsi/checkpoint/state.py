# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Publish method state after the corresponding round has been decided."""

import json

from corsi.contracts.models import screened_versions
from corsi.kernel.execution.supervisor import decode, encode
from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder
from corsi.substrate.storage._archive_storage import artifact_digest, read_regular


def publish(kernel, method, index, state, snapshots, *, baseline="baseline"):
    archive, journal = kernel.archive, kernel.journal
    if archive.get("runtime:recipe:identity") is None:
        return None
    key = f"round:{index + 1}"
    snapshots = sorted(set(snapshots))
    path = f"checkpoints/round-{index + 1}.json"
    encoded = json.loads(json.dumps(encode(state)))
    metadata = dict(checkpoint_id=key, method=method, completed_round=index + 1)
    if (archive.directory / path).exists():
        value = json.loads(read_regular(archive.directory, path))
        if (
            decode(value["state"]) != decode(encoded)
            or value["method"] != method
            or value["requested_snapshots"] != snapshots
        ):
            raise ValueError(f"Checkpoint content conflict: {key}")
        artifact = dict(path=path, sha256=artifact_digest(archive.directory, path))
        journal.event(f"checkpoint:{key}", "checkpoint_committed", artifacts=[artifact], metadata=metadata)
        return value
    inherited = journal.get("branch:state")
    requested_snapshots = snapshots
    selected = set(snapshots)
    selected.add(journal.get("run")["root_id"])
    histories = (state.get("history", ()), *state.get("role_history", {}).values())
    if method in ("default", "multi_candidate", "artifact_group"):
        for history in histories:
            selected.update(screened_versions(history))
    nodes = []
    diagnostic = kernel.operators.get("diagnose", {})
    diagnosis_history = diagnostic.get("config", {}).get("history_enabled")
    tree = method == "tree_exploration"
    through = None
    history_reports = False
    if tree or diagnosis_history or method == "opro":
        from corsi.kernel.state.candidates import CandidateTree

        if diagnosis_history:
            from corsi.kernel.runtime import operator_class

            history_reports = not getattr(operator_class(diagnostic), "comparable_train_history", False)
        lineage_fields = (
            "node_id",
            "attempt_id",
            "parent_snapshot_id",
            "generation",
            "decision_evaluations",
            "search_decision",
            "snapshot_id",
            "status",
            "parent_node_id",
            "promoted",
            "batch_id",
            "slot",
            "source_attempt",
            "evaluations",
            "round",
        )
        if tree:
            # A recovered older round must exclude future attempts and evaluations.
            commit = archive.get(f"runtime:evolution-round:round-{index}:commit")
            if commit is None:
                raise ValueError("Tree checkpoint requires a committed evolution round")
            through = commit["sequence"]
            events = []
            for row in archive.history():
                if row["sequence"] <= through and row["event"].get("metadata", {}).get("invocation") != "manual":
                    events.append(row["event"])
            candidates = CandidateTree(archive, events=events).committed_nodes()
            lineage_fields += ("direction", "selection_reason", "evolution_round", "reason")
        else:
            candidates = CandidateTree(archive).query()
        for node in candidates:
            snapshot = node["snapshot_id"]
            if snapshot is not None:
                selected.add(snapshot)
            elif not tree:
                continue
            nodes.append({key: node[key] for key in lineage_fields if key in node})
    required = {baseline}
    if method == "skillopt":
        required.update(ref for ref in (state["validation"], state.get("best_validation")) if ref is not None)
    if method in ("dgm", "hyperagents"):
        for node in state["archive"]:
            required.update(node.get("eval_ids", ()))
    if method == "meta_harness":
        for node in state["archive"]:
            eval_id = node.get("train_eval_id")
            if eval_id is not None:
                required.add(eval_id)
    if method == "opro":
        required.update(state["evaluations"])
    if method == "ace":
        required.add(f"attempt-{index}-reflection-0:train")
    if method in ("ahe", "rrsi"):
        required.add(state["report"])
    if method == "rrsi":
        required.update(state["calibration"]["evaluation_ids"])
    records = {}
    latest = {}
    for row in archive.query(kind="evaluation_recorded"):
        if through is not None and row["sequence"] > through:
            continue
        event = row["event"]
        sid, purpose, evaluation_id = (event["snapshot"]["snapshot_id"], event["purpose"], event["evaluation_id"])
        if not event.get("metadata", {}).get("complete") or event.get("metadata", {}).get("invocation") == "manual":
            continue
        if evaluation_id in required:
            selected.add(sid)
            records[evaluation_id] = row["sequence"]
        if sid in selected and (nodes or method in ("default", "multi_candidate", "population", "rrsi")):
            if purpose == "train" or (purpose == "val" and history_reports):
                records[evaluation_id] = row["sequence"]
            elif purpose == "val" and sid in requested_snapshots:
                latest[sid] = (evaluation_id, row["sequence"])
    records.update(latest.values())
    reports = sorted(records, key=records.__getitem__)
    snapshots = sorted(selected)
    changes = {}
    for attempt in (attempt for history in histories for attempt in history):
        saved = journal.get(f"{attempt.attempt_id}:change-summary")
        if saved is None and inherited:
            saved = inherited["changes"].get(attempt.attempt_id)
        if saved is not None:
            changes[attempt.attempt_id] = saved
    experiences = kernel.experiences()
    if tree:
        attempts = {attempt.attempt_id for attempt in state["history"]}
        experiences = [row for row in experiences if row["attempt_id"] in attempts]
    prior_metrics = inherited["metric_calls"] if inherited else 0
    from corsi.kernel.evaluation.facts import metric_calls

    value = dict(
        schema_version=1,
        source_run_id=archive.run_id,
        checkpoint_id=key,
        method=method,
        completed_round=index + 1,
        next_round=index + 2,
        state=encoded,
        requested_snapshots=requested_snapshots,
        snapshots=[
            dict(
                path=f"snapshots/{sid}.json",
                sha256=artifact_digest(archive.directory, f"snapshots/{sid}.json"),
            )
            for sid in snapshots
        ],
        evaluations=reports,
        changes=changes,
        candidate_nodes=nodes,
        metric_calls=metric_calls(kernel, through=through) + prior_metrics,
        experiences=experiences,
        planning_run_id=inherited.get("planning_run_id", archive.run_id) if inherited else archive.run_id,
    )
    artifact = archive.write_json_artifact(path, value)
    kernel.checkpoint("checkpoint:before-commit")
    journal.event(f"checkpoint:{key}", "checkpoint_committed", artifacts=[artifact], metadata=metadata)
    return value


def accepts(method, producer, schema):
    if schema != 1:
        return False
    return method == producer or {method, producer} <= {"default", "multi_candidate"}


def imported(kernel, method):
    saved = kernel.journal.get("branch:state")
    if saved is None:
        return 0, None
    if not accepts(method, saved["method"], saved["schema_version"]):
        raise ValueError(f"Checkpoint state is incompatible with {method}")
    return saved["completed_round"], decode(saved["state"])


def _condition_options(evaluation):
    return {
        key: evaluation[key]
        for key in ("repetitions", "seed", "execution_timeout", "grading_timeout")
        if key in evaluation
    }


def report_conditions(evaluator, report, evaluation):
    """Rebuild a report's task subset under the current evaluation consumer."""
    split = report["split"]
    observed = report["conditions"]
    task_ids = tuple(task_id for task_id, _ in observed["tasks"]) if split == "train" else None
    try:
        expected = evaluator.conditions(split, task_ids=task_ids, **_condition_options(evaluation))
    except ValueError:
        return False
    return expected == observed


def validate_imported_reports(archive, tasks, target, benchmark, evaluation, prepared):
    from corsi.substrate.evaluation.evaluator import Evaluator

    evaluator = Evaluator(
        tasks, target, benchmark, None, prepared=prepared, primary_metric=evaluation.get("primary_metric")
    )
    for row in archive.query(kind="evaluation_recorded"):
        event = row["event"]
        if event.get("metadata", {}).get("imported_from"):
            report = EvaluationRecorder(archive).load(event["evaluation_id"])[-1]["report"]
            if not report_conditions(evaluator, report, evaluation):
                raise ValueError(
                    f"Imported evaluation conditions changed: {event['evaluation_id']}. "
                    "Create a new branch to plan evaluation under the current environment."
                )


def report_for(archive, evaluator, evaluation, key, snapshot_id, split, task_ids):
    if archive.get("runtime:branch:state"):
        event = archive.evaluation(key)
        if event and event["event"].get("metadata", {}).get("imported_from"):
            report = EvaluationRecorder(archive).load(key)[-1]["report"]
            expected = evaluator.conditions(
                split,
                task_ids=task_ids,
                **_condition_options(evaluation),
            )
            if (report["snapshot_id"], report["split"], report["conditions"]) != (
                snapshot_id,
                split,
                expected,
            ):
                raise ValueError(f"Imported evaluation does not match the requested plan: {key}")
            return report
    return None
