# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Read-only historical evidence queries, served by the scheduler on demand."""

import difflib
import hashlib
import json
import math
import random
import time
from pathlib import Path

from corsi.substrate.evaluation.evaluator import operator_feedback
from corsi.substrate.storage._archive_storage import artifact_digest, read_regular


class HistoryService:
    def __init__(self, kernel, *, parent_id=None, experiences=(), config=None, proposal_paths=None):
        self.kernel = kernel
        self.parent_id = parent_id
        self.proposal_paths = proposal_paths
        config = kernel.operators["diagnose"]["config"] if config is None else config
        self.max_queries = config.get("history_max_queries", 8)
        self.max_chars = config.get("history_max_chars", 12000)
        # Freeze the catalogue for this stage; queries cannot observe later events.
        self.events = [
            row["event"]
            for row in kernel.archive.history()
            if row["event"].get("metadata", {}).get("invocation") != "manual"
        ]
        self.snapshots = {
            e["snapshot"]["snapshot_id"] for e in self.events if e["kind"] == "snapshot_recorded"
        }
        self.evaluations = {
            e["evaluation_id"]: e
            for e in self.events
            if e["kind"] == "evaluation_recorded" and e["purpose"] in ("train", "val")
        }
        visible_attempts = {
            e["attempt_id"] for e in self.events if e["kind"] == "experience_recorded"
        }
        inherited = kernel.journal.get("branch:state")
        if inherited:
            visible_attempts.update(row["attempt_id"] for row in inherited["experiences"])
        self.experiences = {
            row["attempt_id"]: row for row in experiences if row["attempt_id"] in visible_attempts
        }
        self.calls = 0

    def _candidates(self, request):
        from corsi.kernel.state.candidates import CandidateTree

        nodes = CandidateTree(self.kernel.archive, events=self.events).query(
            scope=request.get("scope", "all"),
            anchor=request.get("anchor", self.parent_id),
            status=request.get("status"),
        )
        # The model gets public search facts, never raw stage artifacts or Gate reasons.
        return [
            dict(
                {
                    k: n[k]
                    for k in (
                        "node_id",
                        "attempt_id",
                        "parent_node_id",
                        "parent_snapshot_id",
                        "snapshot_id",
                        "status",
                        "batch_id",
                        "slot",
                        "source_attempt",
                        "promoted",
                    )
                    if k in n
                },
                evaluations=[
                    {
                        k: e[k]
                        for k in ("evaluation_id", "snapshot_id", "purpose", "complete", "metrics")
                    }
                    for e in n["evaluations"]
                ],
            )
            for n in nodes
        ]

    def _proposals(self, request):
        current = self._report(self.evaluations[request["compare_to"]])
        if current["split"] != "train":
            raise ValueError("Proposals require public Train comparison conditions")
        metric = self.kernel.config["primary_metric"]
        direction = current["conditions"]["metrics"][metric]["direction"]
        paths = request["paths"]
        if not isinstance(paths, list) or not paths or any(not isinstance(p, str) for p in paths):
            raise ValueError("Expected optimization object paths")
        count = request.get("count", 20)
        if type(count) is not int or count < 1:
            raise ValueError("Expected positive proposal count")
        for bound in ("min_score", "max_score"):
            if bound in request and (
                type(request[bound]) not in (int, float) or not math.isfinite(request[bound])
            ):
                raise ValueError("Expected a finite score threshold")
        order = request.get("display_order", "best_first")
        if order not in ("best_first", "ascending"):
            raise ValueError("Unknown proposal display order")
        rows = []
        reports = {}
        for node in self._candidates(request):
            snapshot = node["snapshot_id"]
            if snapshot is None or snapshot not in self.snapshots:
                continue
            files = self._view(snapshot)
            if any(path not in files for path in paths):
                continue
            matches = []
            for event in self.evaluations.values():
                if event["purpose"] != "train" or event["snapshot"]["snapshot_id"] != snapshot:
                    continue
                report = self._report(event)
                if report["complete"] and report["conditions"] == current["conditions"]:
                    matches.append(report)
            if not matches:
                continue
            measured = matches[-1]
            reports[snapshot] = measured
            rows.append(
                dict(
                    node_id=node["node_id"],
                    snapshot_id=snapshot,
                    status=node["status"],
                    evaluation_id=measured["evaluation_id"],
                    score=measured["metrics"][metric],
                    files={p: files[p].decode("utf-8") for p in paths},
                )
            )
        rows.sort(key=lambda r: r["score"], reverse=direction == "maximize")
        leader = reports[rows[0]["snapshot_id"]] if rows else current
        rows = [
            r
            for r in rows
            if ("min_score" not in request or r["score"] >= request["min_score"])
            and ("max_score" not in request or r["score"] <= request["max_score"])
        ]
        shown = rows[:count]
        if order == "ascending":
            shown.sort(key=lambda r: r["score"])
        result = dict(
            metric=metric,
            direction=direction,
            compare_to=request["compare_to"],
            conditions=current["conditions"],
            total=len(rows),
            proposals=shown,
        )
        if "few_shot_size" in request:
            size, cap, seed = (
                request["few_shot_size"],
                request.get("max_evidence_chars", 24000),
                request.get("seed", 42),
            )
            if (
                type(size) is not int
                or size < 1
                or type(cap) is not int
                or cap < 1
                or type(seed) is not int
            ):
                raise ValueError("Invalid evidence sampling configuration")
            tasks = {t.task_id: t.public_input for t in self.kernel.tasks if t.split == "train"}
            sample = random.Random(seed).sample(leader["items"], min(size, len(leader["items"])))
            examples = []
            for item in sample:
                executed = [
                    c["result"]
                    for c in item["calls"]
                    if c["stage"] == "execute"
                    and c.get("result") is not None
                    and not c.get("error")
                ]
                output = executed[-1] if executed else None
                if isinstance(output, dict):
                    output = output.get("output")
                examples.append(
                    dict(
                        task_id=item["task_id"],
                        task=tasks.get(item["task_id"], {}),
                        output=output,
                        metrics=item["scores"],
                    )
                )
            text = json.dumps(examples, ensure_ascii=False)
            result.update(
                evidence=text[:cap],
                evidence_total_chars=len(text),
                evidence_truncated=len(text) > cap,
                evidence_snapshot_id=leader["snapshot_id"],
                evidence_evaluation_id=leader["evaluation_id"],
                evidence_seed=seed,
            )
        return result

    def _view(self, snapshot_id):
        if snapshot_id not in self.snapshots:
            raise ValueError("Unknown run snapshot")
        return self.kernel.snapshots.view(
            self.kernel.snapshots.load(snapshot_id), self.kernel.scope
        ).files

    def _report(self, event):
        # Read only committed report artifacts; EvaluationRecorder.load can repair
        # unfinished persistence, which is deliberately not a query capability.
        token = hashlib.sha256(
            repr((self.kernel.archive.run_id, event["evaluation_id"])).encode()
        ).hexdigest()
        prefix = f"evaluations/{token}/"
        refs = [
            r
            for r in event["artifacts"]
            if r["path"].replace("\\", "/").startswith(prefix) and Path(r["path"]).stem.isdigit()
        ]
        ref = max(refs, key=lambda r: int(Path(r["path"]).stem))
        if artifact_digest(self.kernel.archive.directory, ref["path"]) != ref["sha256"]:
            raise ValueError("Historical report integrity mismatch")
        fact = json.loads(read_regular(self.kernel.archive.directory, ref["path"]))
        report = fact["report"]
        if (
            fact["kind"] != "report"
            or report["evaluation_id"] != event["evaluation_id"]
            or report["run_id"] != self.kernel.archive.run_id
            or report["snapshot_id"] != event["snapshot"]["snapshot_id"]
            or report["split"] != event["purpose"]
        ):
            raise ValueError("Historical report identity mismatch")
        return operator_feedback(report)

    def _public_experience(self, attempt_id):
        row = self.experiences[attempt_id]
        fields = (
            "schema_version",
            "run_id",
            "attempt_id",
            "parent_id",
            "candidate_id",
            "status",
            "tasks",
            "summary",
            "summary_source",
            "failure_kind",
        )
        value = {key: row[key] for key in fields if key in row}
        evaluations = []
        for entry in row.get("evaluations", ()):
            if entry.get("split") not in ("train", "val"):
                continue
            event = self.evaluations.get(entry["evaluation_id"])
            detail = dict(entry)
            if event is not None and event["purpose"] == entry["split"]:
                report = self._report(event)
                detail.update(
                    {key: report[key] for key in ("items", "public_feedback") if key in report}
                )
            evaluations.append(detail)
        value["evaluations"] = evaluations
        return value

    def query(self, request):
        if self.proposal_paths is not None:
            if not isinstance(request, dict) or request.get("kind") != "proposals":
                return dict(error="Only comparable Train proposals are available")
            if request.get("paths") != self.proposal_paths:
                return dict(error="History paths are outside the instruction resource")
        self.calls += 1
        if self.calls > self.max_queries:
            return dict(error="History query budget exhausted")
        try:
            if not isinstance(request, dict):
                raise ValueError("Expected a query object")
            kind = request.get("kind")
            keys = {
                "list": set(),
                "files": {"snapshot_id"},
                "artifact": {"snapshot_id", "path"},
                "diff": {"before", "after", "path"},
                "evaluation": {"evaluation_id"},
                "experience": {"attempt_id"},
                "experience_list": set(),
                "experience_detail": {"attempt_id"},
                "candidates": set(),
                "proposals": {"paths", "compare_to"},
            }
            options = (
                {"scope", "anchor", "status"} if kind in ("candidates", "proposals") else set()
            )
            if kind == "experience_list":
                options.add("status")
            if kind == "proposals":
                options.update(
                    (
                        "count",
                        "min_score",
                        "max_score",
                        "display_order",
                        "few_shot_size",
                        "max_evidence_chars",
                        "seed",
                    )
                )
            if (
                kind not in keys
                or set(request) - {"kind", "offset", "limit"} - options != keys[kind]
            ):
                raise ValueError("Invalid history query fields")
            # Public experience pagination has its own budget, independent of
            # the Diagnose operator's initial history summary.
            is_experience = kind in ("experience_list", "experience_detail")
            max_chars = 12000 if is_experience else self.max_chars
            default_chars = 6000 if is_experience else max_chars
            offset, limit = request.get("offset", 0), request.get("limit", default_chars)
            if (
                type(offset) is not int
                or offset < 0
                or type(limit) is not int
                or not 1 <= limit <= max_chars
            ):
                raise ValueError("Invalid history offset or limit")
            if any(
                not isinstance(request[k], str) or not request[k] for k in keys[kind] - {"paths"}
            ):
                raise ValueError("Expected nonempty query identifiers")
            if kind == "candidates":
                value = self._candidates(request)
            elif kind == "proposals":
                value = self._proposals(request)
            elif kind == "list":
                value = dict(
                    snapshots=sorted(self.snapshots),
                    evaluations=[
                        {k: e[k] for k in ("evaluation_id", "snapshot", "purpose")}
                        for e in self.evaluations.values()
                    ],
                    attempts=[
                        {k: e[k] for k in ("attempt_id", "status", "parent", "candidate") if k in e}
                        for e in self.events
                        if e["kind"] == "attempt_finished"
                    ],
                    experiences=[
                        e["attempt_id"] for e in self.events if e["kind"] == "experience_recorded"
                    ],
                )
            elif kind == "files":
                value = sorted(self._view(request["snapshot_id"]))
            elif kind == "artifact":
                files = self._view(request["snapshot_id"])
                # No path is resolved against the host filesystem.
                value = files[request["path"]].decode("utf-8", "replace")
            elif kind == "diff":
                a, b = self._view(request["before"]), self._view(request["after"])
                path = request["path"]
                if path not in a and path not in b:
                    raise ValueError("Unknown visible path")
                value = "".join(
                    difflib.unified_diff(
                        a.get(path, b"").decode("utf-8", "replace").splitlines(True),
                        b.get(path, b"").decode("utf-8", "replace").splitlines(True),
                        fromfile=f"{request['before']}/{path}",
                        tofile=f"{request['after']}/{path}",
                    )
                )
            elif kind == "experience_list":
                status = request.get("status")
                if status is not None and (not isinstance(status, str) or not status):
                    raise ValueError("Expected a nonempty status")
                value = [
                    dict(attempt_id=row["attempt_id"], status=row.get("status"))
                    for row in reversed(tuple(self.experiences.values()))
                    if status is None or row.get("status") == status
                ]
            elif kind == "experience_detail":
                value = self._public_experience(request["attempt_id"])
            elif kind == "evaluation":
                value = self._report(self.evaluations[request["evaluation_id"]])
            else:
                value = [
                    {
                        k: e["experience"][k]
                        for k in ("attempt_id", "summary", "summary_source")
                        if k in e["experience"]
                    }
                    for e in self.events
                    if e["kind"] == "experience_recorded"
                    and e["attempt_id"] == request["attempt_id"]
                ]
            text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
            return dict(
                kind=kind,
                content=text[offset : offset + limit],
                total_chars=len(text),
                next_offset=offset + limit if offset + limit < len(text) else None,
            )
        except (ValueError, KeyError, TypeError, OSError) as exc:
            return dict(error=f"History query unavailable: {type(exc).__name__}")

    def __call__(self, directory):
        from corsi.kernel.execution.supervisor import publish, read

        for path in sorted((directory / "history").glob("*.request.json")):
            response = path.with_name(path.name.replace(".request.json", ".response.json"))
            if not response.exists():
                publish(response, self.query(read(path)))


class WorkerHistory:
    def __init__(self, directory, deadline):
        self.directory = Path(directory) / "history"
        self.directory.mkdir(exist_ok=True)
        self.deadline = deadline
        self.sequence = 0

    def query(self, request):
        from corsi.kernel.execution.supervisor import publish, read

        self.sequence += 1
        path = self.directory / f"{self.sequence:04d}.request.json"
        response = self.directory / f"{self.sequence:04d}.response.json"
        publish(path, request)
        while not response.exists():
            if time.time() >= self.deadline:
                raise TimeoutError("History query stage deadline expired")
            time.sleep(0.02)
        return read(response)
