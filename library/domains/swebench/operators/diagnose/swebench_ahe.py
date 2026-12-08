# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json
from collections import defaultdict
from dataclasses import asdict
from hashlib import sha256

from corsi.contracts.models import DiagnosisReport
from corsi.views.swebench_trace import git_patch_reference, scored_execution, tool_actions
from library.algorithms.ahe.operators.diagnose.ahe_debugger import AHEDebugger
from library.common.operators._shared.evidence import bounded_evidence
from library.domains.swebench.operators.diagnose.trace_comparison import (
    TraceComparisonDiagnose,
    trace_excerpt,
)

TRACE_SIDES = ("jiuwenswarm", "dsh", "historical_jiuwenswarm")
EDITOR_TRACE_CHARS = 256
EDITOR_PATCH_CHARS = 240


def _patch_evidence(items):
    patches = []
    for item in items:
        execution, _ = scored_execution(item)
        if execution is None:
            continue
        patch = execution["output"].get("model_patch")
        if isinstance(patch, str):
            reference = git_patch_reference(execution)
            patches.append(
                dict(
                    repetition=item["repetition"],
                    patch_empty=not patch.strip(),
                    patch_sha256=reference["sha256"] if reference else sha256(patch.encode("utf-8")).hexdigest(),
                    patch_excerpt=patch[:1000],
                    patch_excerpt_incomplete=len(patch) > 1000,
                )
            )
    return dict(scored_patches=patches)


def _editor_actions(events, omitted=0):
    compact = json.loads(trace_excerpt(events, EDITOR_TRACE_CHARS))
    if isinstance(compact, dict):
        omitted += compact["omitted_events"]
        compact = compact["events"]
    return dict(events=compact, omitted_events=omitted)


def _editor_trace(side):
    excerpt = json.loads(side["events"])
    omitted = 0
    if isinstance(excerpt, dict):
        events = excerpt["events"]
        omitted = excerpt["omitted_events"]
    else:
        events = excerpt if isinstance(excerpt, list) else []
    return dict(
        resolved=side["resolved"],
        patch_empty=side["patch_empty"],
        patch_sha256=side["patch_sha256"],
        **_editor_actions(events, omitted),
    )


class SwebenchPatchDebugger(AHEDebugger):
    """Explain official repository patch scores using the public Train observations."""

    implementation_dependencies = (
        AHEDebugger,
        _patch_evidence,
        _editor_actions,
        scored_execution,
        git_patch_reference,
        tool_actions,
        trace_excerpt,
        bounded_evidence,
    )
    scoring_evidence = staticmethod(_patch_evidence)
    scoring_examples_key = "patch_path_examples"
    scoring_instructions = (
        "The official SWE-bench grader applies the checkout diff exported as git_patch. "
        "Use scored_patches to connect tool actions and patch outcomes to the observed score. "
        "Conversational answers are auxiliary observations. "
    )

    def editor_execution_evidence(self, row):
        actions = []
        for item in row["items"]:
            execution, _ = scored_execution(item)
            if execution is not None:
                events = tool_actions(execution["output"].get("trace") or (), "jiuwenswarm")
                actions.append(dict(repetition=item["repetition"], **_editor_actions(events)))
        return dict(scored_actions=actions)

    def editor_rollout(self, row):
        patches = []
        for patch in row["scored_patches"]:
            excerpt = patch["patch_excerpt"]
            incomplete = patch["patch_excerpt_incomplete"] or len(excerpt) > EDITOR_PATCH_CHARS
            patches.append(
                dict(
                    patch,
                    patch_excerpt=excerpt[:EDITOR_PATCH_CHARS],
                    patch_excerpt_incomplete=incomplete,
                )
            )
        return dict(score=row["score"], scored_patches=patches, **self.editor_execution_evidence(row))

    def editor_summary(self, evidence, limit, *, parent_snapshot_id):
        evidence = dict(evidence)
        rollouts = {task: self.editor_rollout(row) for task, row in evidence.pop("rollouts").items()}
        report = asdict(DiagnosisReport(parent_snapshot_id, ""))
        # Optimize embeds the parsed summary in the diagnosis envelope.
        limit = max(1, limit - len(json.dumps(report, ensure_ascii=False)) + 2)
        reserved = json.dumps({"rollouts": rollouts}, ensure_ascii=False)
        available = limit - len(reserved)
        if available < 0:
            return bounded_evidence(dict(rollouts=rollouts, **evidence), limit)
        if available < 2:
            return reserved
        summary = json.loads(bounded_evidence(evidence, available))
        summary["rollouts"] = rollouts
        return json.dumps(summary, ensure_ascii=False)


class SwebenchAHEDebugger(SwebenchPatchDebugger):
    """Feed scored SWE-bench trace pairs into the native AHE diagnosis loop."""

    implementation_dependencies = (SwebenchPatchDebugger, TraceComparisonDiagnose, _editor_trace)
    task_instructions = (
        "Compare the same-task scored JiuwenSwarm and DSH tool actions and cite original event indexes. "
        "Include both scores, patch emptiness when known, and one observed action difference "
        "with the corresponding event indexes. Separate observations from the proposed cause. "
        "Use DSH shell actions as observations and ground changes in agent.work.normal consumers."
    )

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return TraceComparisonDiagnose.normalize_config(config, base_dir=base_dir)

    def __init__(self, **config):
        self.comparison = TraceComparisonDiagnose(**config)

    def task_evidence(self, parent, rollout, ctx):
        rows = defaultdict(list)
        for pair in self.comparison.paired_evidence(parent, rollout, ctx):
            rows[pair["task_id"]].append(pair)
        return rows

    def editor_execution_evidence(self, row):
        return dict(
            trace_pairs=[
                dict(
                    repetition=pair["repetition"],
                    **{name: _editor_trace(pair[name]) for name in TRACE_SIDES if name in pair},
                )
                for pair in row.get("trace_pairs", ())
            ]
        )

    def debugger_tasks(self, rows, limit):
        def reference_win(task):
            return any(
                pair["jiuwenswarm"]["resolved"] == 0 and pair["dsh"]["resolved"] == 1
                for pair in rows[task].get("trace_pairs", ())
            )

        ordered = sorted(rows, key=lambda task: not reference_win(task))
        selected = ordered[:limit]
        # Reserve one successful JiuwenSwarm example to check for regressions.
        if limit > 1 and selected and all(not rows[task]["score"] for task in selected):
            counterexample = next((task for task in ordered[limit:] if rows[task]["score"]), None)
            if counterexample is not None:
                selected[-1] = counterexample
        return selected
