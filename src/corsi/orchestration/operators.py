# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Stage bindings: business input adaptation and substrate-owned validation."""

import json
from functools import partial

from corsi.contracts.interfaces import DiagnoseContext, FilterContext, GateContext, OptimizeContext
from corsi.contracts.models import VersionSummary, ScopeView
from corsi.contracts.validation import (
    InvalidEvaluationResult,
    validate_selection, validate_rollout_plan, validate_diagnosis,
    validate_optimize_result, validate_decision, validate_train_feedback, validate_joint_diagnosis,
)
from corsi.kernel.execution.supervisor import decode
from corsi.kernel.runtime import operator_class
from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder
from corsi.substrate.evaluation.evaluator import operator_feedback, validation_feedback

from .runtime import BoundOperator


class OperatorBindings:
    def __init__(self, kernel):
        self.kernel = kernel
        bind = partial(BoundOperator, managed_inputs=True)
        self.select = bind("select", self._select, self._validate_select)
        self.rollout = bind("rollout", self._rollout, self._validate_rollout,
                                     self._complete_rollout)
        self.diagnose = bind("diagnose", self._diagnose, self._validate_diagnose)
        self.optimize = bind("optimize", self._optimize, lambda v, i: validate_optimize_result(v))
        self.filter = bind("filter", self._filter, lambda v, i: validate_decision(v))
        self.gate = bind("gate", self._gate, lambda v, i: validate_decision(v))

    def _select(self, item):
        ctx = item["ctx"]
        if getattr(operator_class(self.kernel.operators["select"]), "multiple_parents", False):
            ctx = OptimizeContext(call_id=ctx.call_id, config=ctx.config, inputs=ctx.inputs)
        return item["attempt"], [item["versions"], item["history"], ctx], None

    def _validate_select(self, value, item):
        return validate_selection(value, item["versions"], count=item.get("parent_count"))

    def _rollout(self, item):
        return item["attempt"], [VersionSummary(item["parent"]), item["tasks"],
                                 item["cached"], item["ctx"]], None

    def _validate_rollout(self, value, item):
        return validate_rollout_plan(value, parent_id=item["parent"],
                                    train_task_ids=tuple(t.task_id for t in item["tasks"]),
                                    cached_results=item["cached"])

    def _complete_rollout(self, plan, item, key):
        kernel = self.kernel
        if item.get("defer_evaluation"):
            return plan
        if item.get("report") is not None:
            report = item["report"]
            if set(plan.task_ids) != {task[0] for task in report["conditions"]["tasks"]}:
                raise ValueError("Rollout plan differs from supplied evaluation coverage")
        elif plan.reuse_result_id is not None:
            report = EvaluationRecorder(kernel.archive).load(plan.reuse_result_id)[-1]["report"]
            kernel.journal.put(f"{key}:reference", dict(run_id=kernel.archive.run_id,
                                                      evaluation_id=plan.reuse_result_id))
            # Preserve the established reference consumed by history queries.
            if key == f"{item['attempt']}:rollout":
                kernel.journal.put(f"{item['attempt']}:rollout-reference",
                                   dict(run_id=kernel.archive.run_id, evaluation_id=plan.reuse_result_id))
        else:
            evaluation_id = (f"{item['attempt']}:train" if key == f"{item['attempt']}:rollout"
                             else f"{key}:train")
            report = kernel._evaluate(item.get("evaluation_id", evaluation_id), item["parent"],
                                      "train", item.get("evaluation_attempt", item["attempt"]), plan.task_ids)
        validate_train_feedback(report, parent_id=item["parent"], conditions=report["conditions"])
        return report

    def _operator_config(self, item, stage):
        config = item["ctx"].config
        if self.kernel.operators[stage]["config"].get("benchmark_measurement", False):
            return dict(config, benchmark=json.dumps(self.kernel.benchmark))
        return config

    def _diagnose(self, item):
        parent = self.kernel.snapshots.load(item["parent"])
        view = self.kernel.snapshots.view(parent, self.kernel.scope)
        report = item["report"]
        validate_train_feedback(report, parent_id=parent.snapshot_id, conditions=report["conditions"])
        limited = getattr(operator_class(self.kernel.operators["diagnose"]), "train_only_context", False)
        inputs = dict(item["ctx"].inputs)
        if "joint_branches" in item:
            branches, views, indices = [], [], {}
            for row in item["joint_branches"]:
                source = self.kernel.snapshots.load(row["parent"])
                validate_train_feedback(row["report"], parent_id=source.snapshot_id, conditions=report["conditions"])
                if source.snapshot_id not in indices:
                    indices[source.snapshot_id] = len(views)
                    views.append(self.kernel.snapshots.view(source, self.kernel.scope))
                branches.append(dict(branch_slot=row["branch_slot"], parent=row["parent"],
                    view_index=indices[source.snapshot_id], selection_reason=row["selection_reason"],
                    feedback=operator_feedback(row["report"])))
            shared = {p for p,b in view.files.items() if p.startswith("context/")
                      and all(v.files.get(p) == b for v in views)}
            compact = tuple(ScopeView(v.snapshot_id,{p:b for p,b in v.files.items() if p not in shared}) for v in views)
            inputs.update(joint_branches=branches, joint_parent_views=compact, joint_shared_context=True)
        ctx = DiagnoseContext(call_id=item["attempt"], config=self._operator_config(item, "diagnose"),
                              experiences=() if limited else self.kernel._experiences(), inputs=inputs)
        return item["attempt"], [view, operator_feedback(item["report"]), ctx], parent

    def _validate_diagnose(self, value, item):
        parent = self.kernel.snapshots.load(item["parent"])
        result = validate_diagnosis(value, parent_id=item["parent"],
                                 task_ids=tuple(t[0] for t in item["report"]["conditions"]["tasks"]),
                                 paths=tuple(self.kernel.snapshots.view(parent, self.kernel.scope).files))
        if "joint_branches" in item:
            validate_joint_diagnosis(result, item["joint_branches"])
        return result

    def _optimize(self, item):
        limited = getattr(operator_class(self.kernel.operators["optimize"]), "train_only_context", False)
        ctx = OptimizeContext(call_id=item["attempt"],
                            config=dict(self._operator_config(item, "optimize"), scope=json.dumps(self.kernel.config["scope"])),
                            history=() if limited else item["history"],
                            experiences=() if limited else self.kernel._experiences(), inputs=item["ctx"].inputs)
        return item["attempt"], [None, item["diagnosis"], ctx], self.kernel.snapshots.load(item["parent"])

    def _filter(self, item):
        kernel = self.kernel
        parent = kernel.snapshots.load(item["parent"])
        candidate = kernel.snapshots.load(item["mutation"]["snapshot_id"])
        parent_view = kernel.snapshots.view(parent, kernel.scope)
        candidate_view = kernel.snapshots.view(candidate, kernel.scope)
        inputs = dict(item["ctx"].inputs)
        if getattr(operator_class(kernel.operators["filter"]), "comparison_inputs", False):
            inputs.update(self._comparison_inputs(item, candidate_view))
        return item["attempt"], [parent_view, candidate_view, decode(item["mutation"]["diff"]),
            (validation_feedback(item["report"]) if item.get("group_validation") else operator_feedback(item["report"])), FilterContext(call_id=item["attempt"],
                config=item["ctx"].config, inputs=inputs, history=kernel._change_history(item["history"]))], parent

    def _comparison_inputs(self, item, candidate):
        kernel = self.kernel
        refs = item.get("comparison_versions", (item["parent"],))
        views = [kernel.snapshots.view(kernel.snapshots.load(ref), kernel.scope) for ref in refs]
        obj = kernel.operators["optimize"].get("config", {}).get("optimization_object", {})
        paths = obj.get("paths")
        if paths is None:
            paths = set().union(candidate.files, *(view.files for view in views))
        paths = sorted(path for path in paths if kernel.scope.resolve(path) == "editable")

        def values(view):
            result = {}
            for path in paths:
                content = view.files.get(path)
                if content is not None and obj.get("kind") == "instruction":
                    content = content.decode("utf-8").replace("\r\n", "\n").rstrip("\n")
                result[path] = content
            return result

        return dict(candidate_values=values(candidate), reference_values=[values(view) for view in views])

    def _gate(self, item):
        child, parent = item["child_report"], item["parent_report"]
        feedback = validation_feedback
        if item.get("full_feedback", False):
            validate_train_feedback(parent, parent_id=item["parent"], conditions=parent["conditions"])
            validate_train_feedback(child, parent_id=child["snapshot_id"], conditions=parent["conditions"])
            if not parent["complete"] or not child["complete"]:
                raise InvalidEvaluationResult("Train Gate requires complete comparable feedback")
            feedback = operator_feedback
        context = item["ctx"]
        gate_context = GateContext(call_id=context.call_id, config=context.config, inputs=context.inputs)
        args = [feedback(child), feedback(parent), gate_context]
        paired = self.kernel.config.get("pairwise")
        if paired is not None:
            # Optional pairwise port: one journaled comparison per attempt before the formal Gate.
            report = self.kernel._pairwise(item["attempt"], item["parent"], item["child_report"]["snapshot_id"],
                                           gates=dict(candidate_gate=args[0], parent_gate=args[1]))
            if paired["gate_method"] == "decide_paired":
                args = [args[0], args[1], report, args[2]]
        return item["attempt"], args, None

