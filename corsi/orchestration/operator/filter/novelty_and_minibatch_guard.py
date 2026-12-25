# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Reject repeated visible edits, then compare a shared Train minibatch."""

import random
from dataclasses import replace as dc_replace
from typing import ClassVar

from corsi.contracts.evaluation import validate_report
from corsi.contracts.interfaces import FilterOperator
from corsi.contracts.models import Decision
from corsi.contracts.validation import InvalidEvaluationResult
from corsi.orchestration.operator.filter.resource_guard import check_syntax
from corsi.orchestration.operator.shared.score_interpretation import fraction, gain
from corsi.substrate.configuration import ConfigurationError, fields, integer, number
from corsi.substrate.storage.change_summary import summarize_change


class NoveltyAndMinibatchGuard(FilterOperator):
    retry_safe = True
    execution_mode = "in_process"
    requires_candidate_report: ClassVar[bool] = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        result = fields(config, {}, ("similarity_threshold", "sample_size", "min_gain", "syntax_check"))
        cls(**result)
        return result

    def __init__(self, similarity_threshold, sample_size, min_gain, syntax_check):
        self.similarity_threshold = fraction(similarity_threshold, "similarity_threshold")
        self.sample_size = integer(sample_size, "sample_size", 1)
        self.min_gain = number(min_gain, "min_gain", 0, inclusive=True)
        if not isinstance(syntax_check, bool):
            raise ConfigurationError("syntax_check", "Expected boolean")
        self.syntax_check = syntax_check

    def _static_check(self, parent, candidate, diff_files, ctx) -> Decision:
        diff_obj_fp = getattr(diff_files, "fingerprint", "")
        files = getattr(diff_files, "files", diff_files)
        state = getattr(ctx, "state", None) if ctx is not None else None
        if state is not None:
            prior_records = state.records(
                tiers=("scratch", "retained"),
                origin_parent_id=parent.snapshot_id,
            )
            current_tokens: set[str] | None = None
            for rec in prior_records:
                if rec.snapshot_id == candidate.snapshot_id:
                    if rec.tier == "retained" or rec.outcome != "in_progress" or rec.gate_summary is not None:
                        return Decision(
                            False,
                            f"Repeated change; snapshot {rec.snapshot_id} (already {rec.outcome})",
                            action="abort_proposal",
                        )
                    continue
                if diff_obj_fp and rec.diff_fingerprint and rec.diff_fingerprint == diff_obj_fp:
                    return Decision(
                        False,
                        f"Repeated change; diff fingerprint matching {rec.snapshot_id}",
                        action="abort_proposal",
                    )
                if self.similarity_threshold >= 1.0 or not rec.diff_fingerprint:
                    continue
                if current_tokens is None:
                    current_tokens = set(summarize_change(parent, candidate, files, {}).tokens)
                try:
                    prev_view = state.view(rec.snapshot_id)
                    prev_diff = state.diff(rec.snapshot_id, against=parent.snapshot_id)
                except KeyError:
                    continue
                old_tokens = set(summarize_change(parent, prev_view, prev_diff.files, {}).tokens)
                union = current_tokens | old_tokens
                if not union:
                    continue
                similarity = len(current_tokens & old_tokens) / len(union)
                if similarity >= self.similarity_threshold:
                    return Decision(
                        False,
                        f"Repeated change; similarity={similarity}",
                        action="abort_proposal",
                    )
        if self.syntax_check:
            verdict = check_syntax(parent, candidate, files)
            if not verdict.accepted:
                return Decision(False, verdict.reason, action="reject")
        return Decision(True, "Static novelty and syntax checks passed", action="accept")

    def probe_task_ids(self, parent, candidate, rollout, *, ctx=None, diff_files=()) -> tuple[str, ...]:
        """Return deterministic Train minibatch task IDs only after static novelty/syntax checks pass."""
        if not self._static_check(parent, candidate, diff_files, ctx).accepted:
            return ()
        report = getattr(rollout, "report", rollout)
        if not isinstance(report, dict) or "conditions" not in report:
            return ()
        tasks = [task[0] for task in report["conditions"]["tasks"]]
        if not tasks:
            return ()
        seed = ctx.config.get("seed", 0) if ctx is not None and ctx.config else 0
        return tuple(sorted(random.Random(seed).sample(tasks, min(self.sample_size, len(tasks)))))

    def run(self, request, ctx):
        """Orthogonal static novelty/syntax + optional minibatch comparison (zero ``ctx.probe``)."""
        if type(self).check is not NoveltyAndMinibatchGuard.check:
            return super().run(request, ctx)
        parent = request.parent
        candidate = request.candidate
        diff_obj = getattr(request, "diff", ())
        static = self._static_check(parent, candidate, diff_obj, ctx)
        if not static.accepted:
            return static
        extra = getattr(request, "extra", None) or {}
        merged_inputs = {**dict(ctx.inputs or {}), **dict(extra)} if extra else dict(ctx.inputs or {})
        rollout = getattr(request, "rollout", None)
        report = getattr(rollout, "report", rollout)
        candidate_report = merged_inputs.get("candidate_report")
        if candidate_report is not None and isinstance(report, dict) and "conditions" in report:
            tasks = [task[0] for task in report["conditions"]["tasks"]]
            seed = ctx.config.get("seed", 0) if ctx.config else 0
            batch = tuple(sorted(random.Random(seed).sample(tasks, min(self.sample_size, len(tasks)))))
            if not batch:
                raise InvalidEvaluationResult("Train minibatch comparison requires a nonempty batch")
            cmp_ctx = dc_replace(ctx, inputs=merged_inputs) if extra else ctx
            decision = self._compare_reports(parent, candidate, [report, candidate_report], batch, cmp_ctx)
            return Decision(decision.accepted, decision.reason, action="accept" if decision.accepted else "reject")
        return static

    def check(self, parent, candidate, diff, rollout, ctx):
        summary = summarize_change(parent, candidate, diff, rollout["conditions"])
        current = set(summary.tokens)
        for previous in ctx.history:
            if (previous.parent_id, previous.conditions_id) != (
                summary.parent_id,
                summary.conditions_id,
            ):
                continue
            old = set(previous.tokens)
            similarity = len(current & old) / len(current | old) if current | old else 1.0
            if previous.fingerprint == summary.fingerprint or similarity >= self.similarity_threshold:
                return Decision(False, f"Repeated change; similarity={similarity}")
        if self.syntax_check:
            decision = check_syntax(parent, candidate, diff)
            if not decision.accepted:
                return decision
        candidate_report = ctx.inputs.get("candidate_report") if getattr(ctx, "inputs", None) else None
        if candidate_report is not None:
            tasks = [task[0] for task in rollout["conditions"]["tasks"]]
            batch = tuple(
                sorted(random.Random(ctx.config.get("seed", 0)).sample(tasks, min(self.sample_size, len(tasks))))
            )
            if not batch:
                raise InvalidEvaluationResult("Train minibatch comparison requires a nonempty batch")
            return self._compare_reports(parent, candidate, [rollout, candidate_report], batch, ctx)
        return Decision(True, "Static novelty and syntax checks passed")

    def _accept_improvement(self, improvement, ctx):
        return improvement >= self.min_gain

    def _compare_reports(self, parent, candidate, reports, batch, ctx):
        for report, snapshot in zip(reports, (parent.snapshot_id, candidate.snapshot_id), strict=True):
            validate_report(report)
            matches_source = report["snapshot_id"] == snapshot and report["split"] == "train"
            covered_tasks = {t[0] for t in report["conditions"]["tasks"]}
            if not matches_source or covered_tasks != set(batch):
                raise InvalidEvaluationResult("Invalid Train probe association or coverage")
            if not report["complete"] or any(item["status"] != "graded" for item in report["items"]):
                raise InvalidEvaluationResult("Train probe failed; no improvement decision is available")
        if reports[0]["conditions"] != reports[1]["conditions"]:
            raise InvalidEvaluationResult("Incomparable Train probe conditions")
        improvement = gain(reports[1], reports[0], ctx)
        return Decision(self._accept_improvement(improvement, ctx), f"Train minibatch gain={improvement}")
