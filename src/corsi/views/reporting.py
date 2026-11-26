# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Read committed run facts without preparing or executing runtime components."""

import json
from pathlib import Path

from corsi.substrate.metering.llm_meter import UsageMeter, UsageRecorder
from corsi.substrate.storage._archive_storage import read_regular
from corsi.substrate.storage.archive import Archive
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore


def read_report(directory):
    from corsi.compatibility import record as canonical
    directory = Path(directory).resolve()
    if not directory.is_dir():
        raise FileNotFoundError(directory)
    # Determine identity from a complete archive record, not an uncommitted artifact.
    with (directory / "archive.jsonl").open("rb") as stream:
        first = stream.readline()
    if not first:
        raise ValueError("No committed run identity")
    try:
        run_id = json.loads(first)["event"]["run_id"]
    except (ValueError, KeyError, TypeError) as exc:
        raise ValueError("No readable committed run identity") from exc
    snapshots = {}
    if (directory / "snapshots").is_dir():
        snapshots[run_id] = SnapshotStore(directory, FileRules(lambda _: True, "report"), create=False)
    archive = Archive(directory, run_id, snapshots=snapshots, read_only=True)
    rows = archive.history()
    runtime = {}
    for row in rows:
        event = row["event"]
        if event["kind"] == "runtime_recorded" and "key" in event.get("metadata", {}):
            reference = event["artifacts"][0]
            runtime[event["metadata"]["key"]] = canonical(json.loads(read_regular(directory, reference["path"])))
    identity = runtime.get("recipe:identity")
    if identity is None:
        raise ValueError("No committed Recipe identity")
    final = runtime.get("run:finished")
    state = "stopped" if final is not None else (
        "started" if "run" in runtime else "prepared" if "recipe:prepared" in runtime else "preparing"
    )
    budget = identity["config"]["loop"]["budget"]
    meter = UsageMeter(run_id, lambda _: None, price_file=directory / "preparation/prices.yaml",
                       currency=budget["currency"], cost_basis=budget["cost_basis"],
                       token_limit=budget.get("token_limit"), cost_limit=budget.get("cost_limit"),
                       **runtime.get("recipe:cost-policy", {}))
    meter.restore(UsageRecorder(archive).facts())
    evaluations = []
    for row in archive.query(kind="evaluation_recorded"):
        event = row["event"]
        report = None
        for reference in reversed(event["artifacts"]):
            if reference["path"].startswith("evaluations/"):
                fact = canonical(json.loads(read_regular(directory, reference["path"])))
                if fact["kind"] == "report":
                    report = fact["report"]
                    break
        evaluations.append(dict(
            evaluation_id=event["evaluation_id"], snapshot_id=event["snapshot"]["snapshot_id"],
            split=event["purpose"], invocation=event.get("metadata", {}).get("invocation", "kernel"),
            metrics=event["metrics"],
            failures=[dict(task_id=item["task_id"], repetition=item["repetition"], status=item["status"],
                           stage=item.get("failed_stage"), retries=item.get("retries", 0),
                           cause=next((call.get("failure_facts", {}).get("output", {}).get("failure_kind")
                                       for call in reversed(item["calls"]) if call.get("error")), None))
                      for item in (report or {}).get("items", []) if item["status"] != "graded"],
            **({k: report.get(k) for k in ("complete", "coverage", "planned", "valid", "failure_scored", "warning",
                                          "errors", "cancelled", "not_started", "denominator", "conditions")}
               if report else event.get("metadata", {})),
        ))
    recorded_ids = {evaluation["evaluation_id"] for evaluation in evaluations}
    for key, request in runtime.items():
        if key.startswith("manual-evaluation:") and request["evaluation_id"] not in recorded_ids:
            evaluations.append(dict(request, invocation="manual", status="pending", metrics=None))
    flow = identity["config"].get("orchestrator", {})
    call_artifacts = {event["call_id"]: event["artifacts"][1:]
                      for row in rows if (event := row["event"])["kind"] == "call_result"
                      and len(event["artifacts"]) > 1}
    from corsi.kernel.state.candidates import CandidateTree
    from corsi.kernel.state.versions import version_state
    tree = CandidateTree(archive).summary(primary_metric=identity["config"].get("evaluation", {}).get("primary_metric"),
                                        eligible_ids=version_state(archive)["population"])
    return dict(
        run_id=run_id,
        evolution_tree=tree,
        operators=flow.get("operators", identity["config"].get("operators", {})),
        fixed_operator_stages=identity.get("fixed_operator_stages", []),
        call_artifacts=call_artifacts, status=state, reason=final["reason"] if final else None,
        mode=runtime.get("run:mode", "evolution"),
        sequence=rows[-1]["sequence"] if rows else 0,
        complete_read=archive.tail_offset is None,
        warning=None if archive.tail_offset is None else f"Incomplete archive tail at byte {archive.tail_offset}; showing complete prefix",
        root_id=runtime.get("recipe:root", {}).get("root_id"),
        selected_version=final.get("selected_version") if final else None,
        versions=[r["event"]["snapshot"] for r in archive.query(kind="snapshot_recorded")],
        accepted_versions=archive.accepted_versions(),
        attempts=[dict(attempt_id=r["event"]["attempt_id"], **archive.attempt(r["event"]["attempt_id"]))
                  for r in archive.query(kind="attempt_started")],
        evaluations=evaluations, usage=meter.summary(),
        **({"search": final["search"]} if final and "search" in final else {}),
    )

