# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Evaluate several independent candidates from one round input."""

from corsi.contracts.models import AttemptStatus, AttemptSummary, Stage
from corsi.kernel.batching import FAILURES
from corsi.substrate.metering.llm_meter import BudgetExhausted


class MultiCandidateOrchestrator:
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

        start, state = runtime.import_round("multi_candidate", rescore="versions")
        if state:
            versions, history = state["versions"], state["history"]
        for index in runtime.rounds("multi_candidate", start):
            stop = runtime.stop_reason()
            if stop and not runtime.started(f"attempt-{index}-candidate-0"):
                return finish(stop)
            try:
                attempts = self.round(runtime, index, versions, history, config)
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
            runtime.commit_round("multi_candidate", index, dict(versions=versions, history=history), versions)
        return finish(runtime.stop_reason() or "attempt_limit")

    @staticmethod
    def round(runtime, index, versions, history, config):
        round_id = f"multi-candidate-{index}"
        completed = runtime.load_record(f"{round_id}:finished")
        if completed is not None:
            return completed["attempts"]
        first = f"attempt-{index}-candidate-0"
        runtime.start(first)
        ctx, ops = runtime.context(first), runtime.operators
        select_input = runtime.load_state(f"{round_id}:select-input")
        if select_input is None:
            select_input = runtime.save_state(
                key=f"{round_id}:select-input",
                value=dict(
                    attempt=first,
                    versions=runtime.versions(versions),
                    history=tuple(history),
                    ctx=ctx,
                ),
            )
        try:
            choice = runtime.call(
                ops.select,
                key=f"{first}:select",
                stage_input=select_input,
            )
            parent = choice.parent_id
            rollout = runtime.call(
                ops.rollout,
                key=f"{first}:rollout",
                stage_input=runtime.rollout_input(first, parent, ctx),
            )
            diagnosis = runtime.call(
                ops.diagnose,
                key=f"{first}:diagnose",
                stage_input=dict(attempt=first, parent=parent, ctx=ctx, report=rollout),
            )
            plan = runtime.record(f"{round_id}:optimize-plan", dict(candidate_count=config["candidate_count"]))
        except FAILURES as exc:
            runtime.fail(first, str(exc))
            runtime.record(f"{round_id}:finished", dict(attempts=[first]))
            return [first]
        attempts = [f"attempt-{index}-candidate-{slot}" for slot in range(plan["candidate_count"])]
        for slot, attempt in enumerate(attempts):
            runtime.start(attempt)
            runtime.record(
                f"{attempt}:batch",
                dict(batch_id=round_id, slot=slot, source_attempt=first, parent_snapshot_id=parent),
            )
            if slot:
                runtime.inherit(attempt, first, ("select", "rollout", "diagnose"))
            if runtime.terminal(attempt) is not None:
                continue
            try:
                runtime.call(
                    ops.optimize,
                    key=f"{attempt}:optimize",
                    stage_input=dict(
                        attempt=attempt,
                        parent=parent,
                        diagnosis=diagnosis,
                        ctx=runtime.context(attempt),
                        history=tuple(history),
                    ),
                )
            except FAILURES as exc:
                runtime.fail(attempt, str(exc))
        runtime.record(f"{round_id}:generated", dict(attempts=attempts))
        runtime.checkpoint("multi_candidate:generated")
        valid = []
        screened = []
        compare = ops.compares_candidate_values()
        for attempt in attempts:
            if runtime.terminal(attempt) is not None:
                # A completed earlier slot still contributes its original verdict on resume.
                if (
                    compare
                    and runtime.load_record(f"{attempt}:filter")
                    and runtime.result(f"{attempt}:filter").accepted
                ):
                    screened.append(runtime.result(f"{attempt}:optimize")["snapshot_id"])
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
                    stage_input=dict(
                        attempt=attempt,
                        parent=parent,
                        mutation=mutation,
                        report=rollout,
                        ctx=runtime.context(attempt),
                        history=tuple(history),
                        **({"screened_siblings": tuple(screened)} if compare else {}),
                    ),
                )
                if check.accepted:
                    valid.append(attempt)
                    screened.append(candidate)
                else:
                    runtime.finish_attempt(attempt, "rejected_filter", check.reason, parent=parent, candidate=candidate)
            except FAILURES as exc:
                runtime.fail(attempt, str(exc))
        for attempt in valid:
            candidate = runtime.result(f"{attempt}:optimize")["snapshot_id"]
            try:
                child_report, parent_report = runtime.gate_reports(attempt, parent, candidate)
                decision = runtime.call(
                    ops.gate,
                    key=f"{attempt}:gate",
                    stage_input=dict(
                        attempt=attempt,
                        parent=parent,
                        ctx=runtime.context(attempt),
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
        runtime.record(f"{round_id}:finished", dict(attempts=attempts))
        return attempts


Orchestrator = MultiCandidateOrchestrator


def prepare(config, **requirements):
    return normalize_config(config), {}, False


def normalize_config(config):
    from corsi.substrate.configuration import fields, integer

    config = fields(config, dict(candidate_count=1))
    integer(config["candidate_count"], "candidate_count", 1)
    return config
