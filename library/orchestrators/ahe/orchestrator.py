# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""AHE flow: retain evaluated edits and carry attribution into the next step."""

import json

from corsi.contracts.models import ArtifactRef, OperatorContext, TrainTask
from corsi.contracts.validation import InvalidOperatorOutput
from corsi.kernel.batching import FAILURES
from corsi.kernel.execution.supervisor import ExecutionFailed
from corsi.substrate.metering.llm_meter import BudgetExhausted

from .config import normalize_ahe as normalize_config
from .config import prepare, validate_recipe

__all__ = ["Orchestrator", "normalize_config", "prepare", "validate_recipe"]


def _filter_inputs(inputs):
    try:
        return {"declared_paths": [change["path"] for change in inputs["manifest"]["changes"]]}
    except (KeyError, TypeError) as exc:
        raise InvalidOperatorOutput("AHE manifest must declare change paths") from exc


def _rollback(runtime, config, parent, manifest):
    files = runtime.view(parent).files
    limit = max(1, config["max_evidence_chars"] // len(manifest["changes"]))
    result = {}
    for change in manifest["changes"]:
        path = change["path"]
        content = files.get(path)
        try:
            text = content.decode("utf-8")[:limit] if content is not None else None
        except UnicodeDecodeError:
            text = None
        result[path] = dict(existed=content is not None, content=text)
    return result


def _step(runtime, config, step, current, report, previous, declined):
    key, attempt = f"ahe:step:{step}", f"attempt-{step}"
    saved = runtime.load_record(key)
    if saved is not None:
        current = saved["current_version"]
        # Reuse the evaluation ID; the evaluator loads its durable result.
        report = runtime.evaluation_report(saved["evaluation_id"])
        return current, report, saved["previous"], saved["declined"]
    runtime.start(attempt, parent=current)
    metric = runtime.config["primary_metric"]
    ctx = OperatorContext(
        call_id=attempt,
        config=dict(
            run_id=runtime.run_id,
            step=step,
            seed=runtime.config["run_seed"] + step,
            primary_metric=metric,
            ahe=json.dumps(config, sort_keys=True),
        ),
    )
    ops = runtime.operators
    tasks = tuple(
        TrainTask(t.task_id, json.dumps(t.public_input))
        for t in runtime.tasks
        if t.split == "train"
    )
    report = runtime.call(
        ops.rollout,
        key=f"{attempt}:rollout",
        input=dict(attempt=attempt, parent=current, tasks=tasks, cached=(), ctx=ctx, report=report),
    )
    if {t[0] for t in report["conditions"]["tasks"]} != {t.task_id for t in tasks}:
        raise ValueError("AHE requires full Train rollouts")
    common = dict(attempt=attempt, parent=current, ctx=ctx)
    train_inputs = {t.task_id: t.public_input for t in runtime.tasks if t.split == "train"}
    prior_refs = (
        {}
        if previous is None
        else dict(
            previous_manifest=ArtifactRef(previous["optimize_call"], "ahe-manifest"),
            previous_attribution=ArtifactRef(previous["gate_call"], "ahe-attribution"),
        )
    )
    diagnosis = runtime.call(
        ops.diagnose,
        key=f"{attempt}:diagnose",
        input=dict(
            common,
            report=report,
            artifacts=prior_refs,
            inputs=dict(
                train_inputs=train_inputs,
                declined_edits=declined,
                rollback_sources={} if previous is None else previous["rollback_sources"],
            ),
        ),
    )
    try:
        mutation = runtime.call(
            ops.optimize,
            key=f"{attempt}:optimize",
            input=dict(common, diagnosis=diagnosis, history=()),
        )
    except ExecutionFailed as exc:
        if not exc.timed_out:
            raise
        runtime.fail(attempt, str(exc))
        declined = (declined + [dict(step=step, problem="Mutation timed out")])[-4:]
        runtime.record(
            key,
            dict(
                current_version=current,
                evaluation_id=report["evaluation_id"],
                previous=previous,
                declined=declined,
            ),
        )
        return current, report, previous, declined
    if mutation["snapshot_id"] is None:
        decline = runtime.artifact(f"{attempt}:optimize", "ahe-declined") or dict(
            problem="No actual diff"
        )
        runtime.finish_attempt(attempt, "no_change", decline["problem"], parent=current)
        declined = (declined + [dict(step=step, **decline)])[-4:]
    else:
        prediction = ArtifactRef(f"{attempt}:optimize", "ahe-manifest")
        runtime.record_candidate(attempt, current, mutation, report)
        check = runtime.call(
            ops.filter,
            key=f"{attempt}:filter",
            adapt_inputs=_filter_inputs,
            input=dict(
                common,
                mutation=mutation,
                report=report,
                history=(),
                artifacts=dict(manifest=prediction),
            ),
        )
        if check.accepted:
            candidate = mutation["snapshot_id"]
            child = runtime.evaluate(f"{attempt}:candidate-train", candidate, "train", attempt)
            if (
                not child["complete"]
                or not report["complete"]
                or child["conditions"] != report["conditions"]
            ):
                raise ValueError("AHE requires complete comparable full Train evaluations")
            gate_call = f"{attempt}:gate"
            decision = runtime.call(
                ops.gate,
                key=gate_call,
                input=dict(
                    common,
                    child_report=child,
                    parent_report=report,
                    full_feedback=True,
                    artifacts=dict(manifest=prediction),
                ),
            )
            if not decision.accepted:
                raise ValueError("AHE attribution must retain every evaluated edit")
            manifest = runtime.artifact(prediction.call_key, prediction.name, required=True)
            previous = dict(
                optimize_call=prediction.call_key,
                gate_call=gate_call,
                rollback_sources=_rollback(runtime, config, current, manifest),
            )
            runtime.retain_update(
                attempt,
                current,
                candidate,
                decision.reason,
                reports=(report, child),
                decision=decision,
            )
            runtime.activate(candidate, key=f"{attempt}:activate")
            runtime.checkpoint("ahe:activated")
            current, report = candidate, child
        else:
            runtime.finish_attempt(
                attempt,
                "rejected_filter",
                check.reason,
                parent=current,
                candidate=mutation["snapshot_id"],
            )
            declined = (declined + [dict(step=step, problem=check.reason)])[-4:]
    runtime.record(
        key,
        dict(
            current_version=current,
            evaluation_id=report["evaluation_id"],
            previous=previous,
            declined=declined,
        ),
    )
    return current, report, previous, declined


class AHEOrchestrator:
    def run(self, ctx):
        runtime, config, root = ctx.runtime, dict(ctx.config), ctx.root
        report = runtime.evaluate("ahe:baseline", root, "train")
        if not report["complete"]:
            raise ValueError("AHE baseline requires complete full Train results")
        current, previous, declined = root, None, []
        metric = runtime.config["primary_metric"]
        direction = report["conditions"]["metrics"][metric]["direction"]
        sign = 1 if direction == "maximize" else -1
        best, best_score = root, sign * report["metrics"][metric]
        start, state = runtime.import_round("ahe")
        if state:
            current, previous, declined = state["current"], state["previous"], state["declined"]
            best, best_score = state["best"], state["best_score"]
            report = runtime.evaluation_report(state["report"])
        target = sign * config["target_score"]
        reason = "target_score" if sign * report["metrics"][metric] >= target else "max_steps"
        for step in range(start, config["max_steps"] if reason == "max_steps" else 0):
            stop = runtime.stop_reason()
            if stop:
                reason = stop
                break
            try:
                current, report, previous, declined = _step(
                    runtime, config, step, current, report, previous, declined
                )
                score = sign * report["metrics"][metric]
                if score > best_score:
                    best, best_score = current, score
                evidence = {}
                if previous is not None:
                    for field, name in (
                        ("optimize_call", "ahe-manifest"), ("gate_call", "ahe-attribution")
                    ):
                        call = previous[field]
                        evidence[f"{call}/{name}"] = runtime.checkpoint_artifact(call, name)
                runtime.commit_round(
                    "ahe", step,
                    dict(current=current, previous=previous, declined=declined, best=best,
                         best_score=best_score, report=report["evaluation_id"], evidence=evidence),
                    [current, best],
                    baseline="ahe:baseline",
                )
                if score >= target:
                    reason = "target_score"
                    break
            except BudgetExhausted as exc:
                current = runtime.version_state()["current_version"]
                reason = str(exc)
                break
            except FAILURES as exc:
                runtime.fail(f"attempt-{step}", str(exc))
                if (
                    isinstance(exc, ExecutionFailed)
                    and exc.timed_out
                    and runtime.stop_reason() == "deadline"
                ):
                    reason = "deadline"
                    break
                raise
        if reason == "max_steps" and runtime.stop_reason() == "deadline":
            reason = "deadline"
        current = runtime.version_state()["current_version"]
        selected = best if reason == "deadline" else current
        runtime.promote(selected, key="ahe:promotion")
        return runtime.finish_selected(reason, [selected], selected)


Orchestrator = AHEOrchestrator

configurable_operators = ("rollout", "diagnose", "optimize", "filter")
fixed_operators = {"gate": {"use": "ahe_attribution_gate"}}
