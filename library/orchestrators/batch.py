# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Generate a batch before scoring and deciding each candidate."""

from corsi.contracts.models import AttemptStatus, AttemptSummary, Stage, TrainTask
from corsi.contracts.validation import InvalidEvaluationResult, validate_batch_score_plan
from corsi.kernel.batching import FAILURES
from corsi.substrate.metering.llm_meter import BudgetExhausted


class BatchOrchestrator:
    def run(self, ctx):
        baseline = ctx.runtime.evaluate("baseline", ctx.root, "val")
        if not baseline["complete"]:
            return ctx.runtime.finish(ctx.runtime.stop_reason() or "baseline_failed", [])
        runtime, initial = ctx.runtime, [ctx.root]
        config = dict(ctx.config)
        versions, history = list(initial), []

        def finish(reason):
            for version in runtime.accepted_versions():
                if version not in versions:
                    versions.append(version)
            return runtime.finish(reason, versions)

        start, state = runtime.import_round("batch", rescore="versions")
        if state:
            versions, history = state["versions"], state["history"]
        for index in range(start, runtime.max_attempts):
            stop = runtime.stop_reason()
            if stop:
                return finish(stop)
            try:
                attempts = self.batch(runtime, index, versions, history, config)
            except BudgetExhausted as exc:
                return finish(str(exc))
            for attempt in attempts:
                event = runtime.terminal(attempt)
                runtime.record_experience(event)
                if event["status"] == "promoted":
                    versions.append(event["candidate"]["snapshot_id"])
                history.append(
                    AttemptSummary(
                        attempt,
                        event.get("parent", {}).get("snapshot_id"),
                        event.get("candidate", {}).get("snapshot_id"),
                        AttemptStatus(event["status"]),
                        event["status"],
                        Stage(event["stage"]) if "stage" in event else None,
                    )
                )
            runtime.commit_round("batch", index, dict(versions=versions, history=history), versions)
        return finish(runtime.stop_reason() or "attempt_limit")

    def batch(self, runtime, index, versions, history, config):
        batch_id = f"batch-{index}"
        completed = runtime.load_record(f"{batch_id}:finished")
        if completed is not None:
            return completed["attempts"]
        first = f"attempt-{index}-candidate-0"
        runtime.start(first)
        ctx, ops = runtime.context(first), runtime.operators
        try:
            choice = runtime.call(
                ops.select,
                key=f"{first}:select",
                input=dict(
                    attempt=first,
                    versions=runtime.versions(versions),
                    history=tuple(history),
                    ctx=ctx,
                ),
            )
            parent = choice.parent_id
            rollout = runtime.call(
                ops.rollout, key=f"{first}:rollout", input=runtime.rollout_input(first, parent, ctx)
            )
            diagnosis = runtime.call(
                ops.diagnose,
                key=f"{first}:diagnose",
                input=dict(attempt=first, parent=parent, ctx=ctx, report=rollout),
            )
            plan = runtime.record(
                f"{batch_id}:optimize-plan", dict(candidate_count=config["candidate_count"])
            )
        except FAILURES as exc:
            runtime.fail(first, str(exc))
            runtime.record(f"{batch_id}:finished", dict(attempts=[first]))
            return [first]
        attempts = [f"attempt-{index}-candidate-{slot}" for slot in range(plan["candidate_count"])]
        for slot, attempt in enumerate(attempts):
            runtime.start(attempt)
            runtime.record(
                f"{attempt}:batch",
                dict(batch_id=batch_id, slot=slot, source_attempt=first, parent_snapshot_id=parent),
            )
            if slot:
                runtime.inherit(attempt, first, ("select", "rollout", "diagnose"))
            if runtime.terminal(attempt) is not None:
                continue
            try:
                runtime.call(
                    ops.optimize,
                    key=f"{attempt}:optimize",
                    input=dict(
                        attempt=attempt,
                        parent=parent,
                        diagnosis=diagnosis,
                        ctx=ctx,
                        history=tuple(history),
                    ),
                )
            except FAILURES as exc:
                runtime.fail(attempt, str(exc))
        runtime.record(f"{batch_id}:generated", dict(attempts=attempts))
        runtime.checkpoint("batch:generated")
        valid = []
        for attempt in attempts:
            event = runtime.terminal(attempt)
            if event is not None:
                if event["status"] in ("promoted", "rejected_gate"):
                    valid.append(attempt)
                continue
            mutation = runtime.result(f"{attempt}:optimize")
            candidate = mutation["snapshot_id"]
            try:
                if candidate is None:
                    runtime.finish_attempt(attempt, "no_change", "No actual diff", parent=parent)
                    continue
                runtime.record_candidate(attempt, parent, mutation, rollout)
                check = runtime.call(
                    ops.filter,
                    key=f"{attempt}:filter",
                    input=dict(
                        attempt=attempt,
                        parent=parent,
                        mutation=mutation,
                        report=rollout,
                        ctx=ctx,
                        history=tuple(history),
                    ),
                )
                if check.accepted:
                    valid.append(attempt)
                else:
                    runtime.finish_attempt(
                        attempt, "rejected_filter", check.reason, parent=parent, candidate=candidate
                    )
            except FAILURES as exc:
                runtime.fail(attempt, str(exc))
        tasks = tuple(TrainTask(t.task_id, "") for t in runtime.tasks if t.split == "train")
        reports = []
        if valid:
            saved = runtime.load_record(f"{batch_id}:scores")
            if saved is not None:
                reports = saved["reports"]
            else:
                snapshots = tuple(runtime.result(f"{a}:optimize")["snapshot_id"] for a in valid)
                try:
                    score_plan = runtime.policy(
                        f"{batch_id}:score-plan",
                        config["score"],
                        "plan_scores",
                        [snapshots, tasks, ctx],
                        lambda v: validate_batch_score_plan(v, tasks),
                        stage="gate",
                    )
                except FAILURES as exc:
                    for attempt in valid:
                        if runtime.terminal(attempt) is None:
                            runtime.fail(attempt, str(exc))
                    valid = []
                for attempt in valid:
                    candidate = runtime.result(f"{attempt}:optimize")["snapshot_id"]
                    try:
                        report = runtime.evaluate(
                            f"{attempt}:batch-train",
                            candidate,
                            "train",
                            attempt,
                            tuple(score_plan["task_ids"]),
                        )
                        if not report["complete"]:
                            raise InvalidEvaluationResult("Batch candidate scoring is incomplete")
                        reports.append(
                            dict(
                                attempt_id=attempt,
                                snapshot_id=candidate,
                                evaluation_id=report["evaluation_id"],
                            )
                        )
                    except FAILURES as exc:
                        if runtime.terminal(attempt) is None:
                            runtime.fail(attempt, str(exc))
                runtime.record(f"{batch_id}:scores", dict(reports=reports))
            runtime.checkpoint("batch:scored")
            for row in reports:
                attempt, candidate = row["attempt_id"], row["snapshot_id"]
                if runtime.terminal(attempt) is not None:
                    continue
                try:
                    child_report, parent_report = runtime.gate_reports(
                        attempt, parent, candidate, score_train=False
                    )
                    decision = runtime.call(
                        ops.gate,
                        key=f"{attempt}:gate",
                        input=dict(
                            attempt=attempt,
                            parent=parent,
                            ctx=ctx,
                            child_report=child_report,
                            parent_report=parent_report,
                        ),
                    )
                    runtime.conclude_gate(
                        attempt,
                        parent,
                        candidate,
                        decision,
                        (parent_report, child_report),
                        accept=decision.accepted,
                    )
                except FAILURES as exc:
                    runtime.fail(attempt, str(exc))
        runtime.record(f"{batch_id}:finished", dict(attempts=attempts))
        return attempts


Orchestrator = BatchOrchestrator


def prepare(config, *, implementation, **requirements):
    from corsi.substrate.configuration import fields, integer

    config = fields(config, dict(candidate_count=1), ("score",))
    integer(config["candidate_count"], "candidate_count", 1)
    identity = dict(
        candidate_count=config["candidate_count"],
        score=implementation(config["score"], "plan_scores"),
    )
    return config, {"batch": identity}, False


operator_kinds = {"score": "batch_score"}
required_operators = ("score",)


def normalize_config(config):
    from corsi.substrate.configuration import fields, integer

    config = fields(config, dict(candidate_count=1))
    integer(config["candidate_count"], "candidate_count", 1)
    return config
