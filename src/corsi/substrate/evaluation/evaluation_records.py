# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Durable evaluation facts and final S_04 references.

A failed write retains the exact pending fact. retry_pending only persists that
fact; resuming scheduling after a failed write belongs to the kernel.
"""

import copy
import hashlib
import json
from datetime import UTC, datetime

from corsi.substrate.storage.archive import Archive


class EvaluationRecorder:
    def __init__(self, archive: Archive, *, invocation=None, imported_from=None):
        self.invocation = invocation
        self.imported_from = imported_from
        self.archive = archive
        self.pending = None
        self.sequence = 0
        self.artifacts = []
        self.identity = None
        self.facts = []

    def load(self, evaluation_id):
        from corsi.substrate.storage._archive_storage import artifact_digest, read_regular

        identity = (self.archive.run_id, evaluation_id)
        if self.identity is not None and identity != self.identity:
            raise ValueError("A recorder belongs to one evaluation")
        self.identity = identity
        token = hashlib.sha256(repr(identity).encode()).hexdigest()
        directory = self.archive.directory / "evaluations" / token
        self.facts, self.artifacts = [], []
        if directory.exists():
            paths = sorted(directory.glob("*.json"), key=lambda p: int(p.stem))
            for index, path in enumerate(paths):
                if path.stem != str(index):
                    raise ValueError("Gap in evaluation fact sequence")
                relative = path.relative_to(self.archive.directory).as_posix()
                from corsi.compatibility import record as canonical

                fact = canonical(json.loads(read_regular(self.archive.directory, relative)))
                plan = fact["report"] if fact["kind"] == "report" else fact
                if (plan["run_id"], plan["evaluation_id"]) != identity:
                    raise ValueError("Wrong evaluation artifact association")
                self.facts.append(fact)
                self.artifacts.append(
                    dict(path=relative, sha256=artifact_digest(self.archive.directory, relative))
                )
        self.sequence = len(self.facts)
        # A terminal report may exist before its index event was committed.
        if (
            self.facts
            and self.facts[-1]["kind"] == "report"
            and self.archive.evaluation(evaluation_id) is None
        ):
            from corsi.contracts.evaluation import validate_report

            validate_report(self.facts[-1]["report"])
            final = self.facts.pop()
            self.artifacts.pop()
            self.sequence -= 1
            self(final)
        return copy.deepcopy(self.facts)

    def __call__(self, fact: dict) -> None:
        if self.pending is not None:
            raise RuntimeError("Resolve pending persistence before advancing")
        plan = fact["report"] if fact["kind"] == "report" else fact
        identity = (plan["run_id"], plan["evaluation_id"])
        if self.identity is not None and identity != self.identity:
            raise ValueError("A recorder belongs to one evaluation")
        self.identity = identity
        token = hashlib.sha256(repr(identity).encode()).hexdigest()
        event = None
        if fact["kind"] == "report":
            conditions = plan["conditions"]
            event = dict(
                record_id=f"evaluation:{token}",
                run_id=plan["run_id"],
                occurred_at=datetime.fromtimestamp(plan.get("started_at", 0), UTC).isoformat(),
                kind="evaluation_recorded",
                evaluation_id=plan["evaluation_id"],
                snapshot=dict(run_id=plan["run_id"], snapshot_id=plan["snapshot_id"]),
                purpose=plan["split"],
                conditions=dict(
                    split=plan["split"],
                    task_ids=[t[0] for t in conditions["tasks"]],
                    task_set_id=plan["conditions_id"],
                    grader_id=conditions["grader"],
                    runtime_id=conditions["runtime"],
                ),
                metrics=plan["metrics"],
                metadata=dict(complete=plan["complete"], coverage=plan["coverage"]),
            )
            from corsi.substrate.storage.run_events import event_context

            for field in ("call_id", "trace_id", "span_id", "parent_span_id"):
                if event_context.get().get(field):
                    event[field] = event_context.get()[field]
            if self.imported_from is not None:
                event["metadata"]["imported_from"] = self.imported_from
            if self.invocation is not None:
                event["metadata"]["invocation"] = self.invocation
            if plan["attempt_id"] is not None:
                event["attempt_id"] = plan["attempt_id"]
        self.pending = (f"evaluations/{token}/{self.sequence}.json", copy.deepcopy(fact), event)
        self.retry_pending()

    def retry_pending(self) -> None:
        if self.pending is None:
            return
        path, fact, event = self.pending
        artifact = self.archive.write_json_artifact(path, fact)
        if event is not None:
            event["artifacts"] = [*self.artifacts, artifact]
            for item in fact["report"]["items"]:
                for call in item["calls"]:
                    result = call.get("result")
                    if (
                        call["stage"] == "grade"
                        and isinstance(result, dict)
                        and isinstance(result.get("scores"), dict)
                    ):
                        for reference in result.get("artifacts", []):
                            if reference not in event["artifacts"]:
                                event["artifacts"].append(reference)
            from corsi.substrate.storage.run_events import for_archive

            for_archive(self.archive).append_fact(event)
        self.artifacts.append(artifact)
        self.facts.append(copy.deepcopy(fact))
        self.sequence += 1
        self.pending = None
