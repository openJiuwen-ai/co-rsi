# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Read committed run facts without preparing or executing runtime components."""

import json
from collections import Counter
from pathlib import Path

from corsi.substrate.metering.llm_meter import UsageMeter, UsageRecorder
from corsi.substrate.storage._archive_storage import read_regular
from corsi.substrate.storage.archive import Archive
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from corsi.views.metrics import declaration, formatted_scores


def _failure_cause(item):
    for call in reversed(item["calls"]):
        if call.get("error"):
            output = call.get("failure_facts", {}).get("output")
            if isinstance(output, dict):
                return output.get("failure_kind")
            return None
    return None


def _evaluation_report(directory, event):
    path = event.get("metadata", {}).get("report_path")
    if not path:
        return None
    if not any(ref["path"] == path for ref in event["artifacts"]):
        raise ValueError("Evaluation report is not a committed artifact")
    fact = json.loads(read_regular(directory, path))
    if not isinstance(fact, dict) or fact.get("kind") != "report":
        raise ValueError("Evaluation report does not identify a report fact")
    report = fact["report"]
    if (report["run_id"], report["evaluation_id"], report["snapshot_id"], report["split"]) != (
        event["run_id"],
        event["evaluation_id"],
        event["snapshot"]["snapshot_id"],
        event["purpose"],
    ):
        raise ValueError("Evaluation report has the wrong run, evaluation, snapshot or split")
    return report


def open_committed_archive(directory, *, run_id=None, legacy_record_format=None):
    from corsi.run.run_format import validate

    directory = Path(directory).resolve()
    if not directory.is_dir():
        raise FileNotFoundError(directory)
    validate(directory, None, legacy_record_format=legacy_record_format)
    with (directory / "archive.jsonl").open("rb") as stream:
        first = stream.readline()
    if not first.endswith(b"\n"):
        raise ValueError("No committed run identity")
    try:
        recorded_id = json.loads(first)["event"]["run_id"]
    except (ValueError, KeyError, TypeError) as exc:
        raise ValueError("No readable committed run identity") from exc
    if run_id is not None and run_id != recorded_id:
        raise ValueError("Report belongs to another run")
    snapshots = {}
    if (directory / "snapshots").is_dir():
        snapshots[recorded_id] = SnapshotStore(directory, FileRules(lambda _: True, "report"), create=False)
    return Archive(directory, recorded_id, snapshots=snapshots, read_only=True)


def committed_runtime(archive, key):
    for row in archive.query(kind="runtime_recorded"):
        event = row["event"]
        if event.get("metadata", {}).get("key") == key:
            reference = event["artifacts"][0]
            return json.loads(read_regular(archive.directory, reference["path"]))
    return None


def committed_prepared(archive):
    value = committed_runtime(archive, "recipe:benchmark")
    if value is not None and value.get("schema_version") != 2:
        raise ValueError("Expected PreparedBenchmark schema version 2")
    return value


def prepared_declaration(prepared, identity):
    if prepared is None:
        return {}
    public = declaration(prepared["conditions"])
    execution = prepared["conditions"].get("execution", {})
    grading = prepared["conditions"].get("grading", {})
    for source, key in (
        (execution, "variant"),
        (execution, "fixed_operator"),
        (grading, "suite_policy"),
    ):
        if key in source:
            public[key] = source[key]
    selected = identity["config"].get("evaluation", {}).get("primary_metric")
    if selected is not None:
        if selected not in public["metrics"]:
            raise ValueError("Configured primary metric is absent from committed Benchmark")
        public["primary_metric"] = selected
    return public


def read_report(directory):
    from corsi.compatibility import record as canonical
    from corsi.run.run_format import validate
    from corsi.views.usage import explain

    archive = open_committed_archive(directory)
    directory, run_id = archive.directory, archive.run_id
    rows = archive.history()
    runtime = {}
    report_keys = {
        "recipe:identity",
        "recipe:prepared",
        "recipe:root",
        "recipe:cost-policy",
        "run",
        "run:finished",
        "run:mode",
    }
    for row in rows:
        event = row["event"]
        key = event.get("metadata", {}).get("key")
        eligible = event["kind"] == "runtime_recorded" and isinstance(key, str)
        if eligible and (key in report_keys or key.startswith(("manual-evaluation:", "hotfix:round:"))):
            reference = event["artifacts"][0]
            value = json.loads(read_regular(directory, reference["path"]))
            runtime[key] = value if key == "recipe:identity" else canonical(value)
    identity = runtime.get("recipe:identity")
    if identity is None:
        raise ValueError("No committed Recipe identity")
    validate(directory, identity)
    prepared = committed_prepared(archive)
    benchmark = prepared_declaration(prepared, identity)
    task_counts = None if prepared is None else dict(Counter(task["split"] for task in prepared["tasks"]))
    final = runtime.get("run:finished")
    state = (
        "stopped"
        if final is not None
        else ("started" if "run" in runtime else "prepared" if "recipe:prepared" in runtime else "preparing")
    )
    budget = dict(identity["config"]["loop"]["budget"])
    hotfix_rounds = []
    hotfix_revisions = {}
    for key, value in runtime.items():
        if key.startswith("hotfix:round:") and value["requests"]:
            hotfix_rounds.append(dict(key=key, revisions=[r["revision"] for r in value["requests"]]))
            for request in value["requests"]:
                budget.update(request["changes"].get("budget", {}))
                hotfix_revisions[request["revision"]] = request
    meter = UsageMeter(
        run_id,
        lambda _: None,
        price_file=directory / "preparation/prices.yaml",
        currency=budget["currency"],
        cost_basis=budget["cost_basis"],
        token_limit=budget.get("token_limit"),
        cost_limit=budget.get("cost_limit"),
        **runtime.get("recipe:cost-policy", {}),
    )
    usage_facts = UsageRecorder(archive).facts()
    meter.restore(usage_facts)
    usage = meter.summary()
    evaluations = []
    for row in archive.query(kind="evaluation_recorded"):
        event = row["event"]
        report = _evaluation_report(directory, event)
        if event.get("metadata", {}).get("invocation") != "manual" and (
            event["evaluation_id"].endswith(":showcase")
            and any(task_id.endswith("@showcase") for task_id in event["conditions"]["task_ids"])
        ):
            continue  # Legacy managed showcases were indexed as Train evaluations.
        report_fields = (
            "complete",
            "coverage",
            "planned",
            "valid",
            "failure_scored",
            "warning",
            "errors",
            "cancelled",
            "not_started",
            "denominator",
            "conditions",
        )
        evaluations.append(
            dict(
                evaluation_id=event["evaluation_id"],
                snapshot_id=event["snapshot"]["snapshot_id"],
                split=event["purpose"],
                invocation=event.get("metadata", {}).get("invocation", "kernel"),
                metrics=event["metrics"],
                formatted_metrics=formatted_scores(report, details=True),
                failures=[
                    dict(
                        task_id=item["task_id"],
                        repetition=item["repetition"],
                        status=item["status"],
                        stage=item.get("failed_stage"),
                        retries=item.get("retries", 0),
                        cause=_failure_cause(item),
                    )
                    for item in (report or {}).get("items", [])
                    if item["status"] != "graded"
                ],
                **({key: report.get(key) for key in report_fields} if report else event.get("metadata", {})),
            )
        )
    recorded_ids = {evaluation["evaluation_id"] for evaluation in evaluations}
    for key, request in runtime.items():
        if key.startswith("manual-evaluation:") and request["evaluation_id"] not in recorded_ids:
            evaluations.append(dict(request, invocation="manual", status="pending", metrics=None))
    flow = identity["config"].get("orchestrator", {})
    call_artifacts = {}
    for row in rows:
        event = row["event"]
        if event["kind"] == "call_result" and len(event["artifacts"]) > 1:
            call_artifacts[event["call_id"]] = event["artifacts"][1:]
    from corsi.kernel.state.candidates import CandidateTree
    from corsi.kernel.state.versions import version_state

    evidence = final.get("selected_evaluation") if final else None
    selected_record = archive.evaluation(evidence["evaluation_id"]) if evidence else None
    selected_event = selected_record["event"] if selected_record else None
    train_search = selected_event["purpose"] == "train" if selected_event else flow.get("use") == "opro"
    tree = CandidateTree(archive).summary(
        primary_metric=benchmark.get("primary_metric"),
        eligible_ids=final["versions"]
        if final and (train_search or "selected_search" in final)
        else version_state(archive)["population"],
        score_split="train" if train_search else "val",
        score_conditions=selected_event["conditions"]["task_set_id"] if selected_event else None,
        selected_evaluation=selected_event["evaluation_id"] if selected_event else None,
    )
    return dict(
        run_id=run_id,
        evolution_tree=tree,
        operators=flow.get("operators", identity["config"].get("operators", {})),
        fixed_operator_stages=identity.get("fixed_operator_stages", []),
        call_artifacts=call_artifacts,
        status=state,
        reason=final["reason"] if final else None,
        mode=runtime.get("run:mode", "evolution"),
        sequence=rows[-1]["sequence"] if rows else 0,
        complete_read=archive.tail_offset is None,
        warning=None
        if archive.tail_offset is None
        else (f"Incomplete archive tail at byte {archive.tail_offset}; showing complete prefix"),
        root_id=runtime.get("recipe:root", {}).get("root_id"),
        selected_version=final.get("selected_version") if final else None,
        **{key: final[key] for key in ("selected_evaluation", "selected_search") if final and key in final},
        versions=[r["event"]["snapshot"] for r in archive.query(kind="snapshot_recorded")],
        accepted_versions=archive.accepted_versions(),
        attempts=[
            dict(attempt_id=r["event"]["attempt_id"], **archive.attempt(r["event"]["attempt_id"]))
            for r in archive.query(kind="attempt_started")
        ],
        benchmark=benchmark,
        task_counts=task_counts,
        evaluations=evaluations,
        usage=usage,
        usage_context=explain(usage, usage_facts, benchmark.get("grading_metering")),
        **(
            {"hotfix_rounds": hotfix_rounds, "hotfix_revisions": list(hotfix_revisions.values())}
            if hotfix_rounds
            else {}
        ),
        **({"search": final["search"]} if final and "search" in final else {}),
    )
