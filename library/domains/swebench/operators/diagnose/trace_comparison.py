# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Compare the current JiuwenSwarm parent against a scored DSH Train reference."""

import json
from collections import Counter

from corsi.contracts.validation import InvalidOperatorOutput
from corsi.views.swebench_trace import scored_trace, tool_actions
from library.common.operators.diagnose.component_rca import ComponentDiagnose, _context
from library.common.operators.diagnose.structured_rca_diagnoser import StructuredRCADiagnoser


class _TraceEvidenceDiagnoser(StructuredRCADiagnoser):
    method_instructions = (
        "Each Train item compares the current JiuwenSwarm parent and a frozen DSH result. "
        "Compare locate, inspect, edit, check and termination calls using their observed "
        "outcomes and trace offsets. Treat DSH shell commands as evidence of behavior, "
        "and propose only actions available to JiuwenSwarm. Tie each finding to task_ids "
        "and include trace offsets in the observation. Look for repeated patterns, use "
        "matched outcome ties and counterexamples, and avoid task-specific changes."
    )


def trace_excerpt(events, limit):
    """Retain whole actions and their offsets, sampling before repeated reads."""

    def encode(value):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

    full = encode(events)
    if len(full) <= limit:
        return full
    actions = Counter(event["action"] for event in events if event.get("phase") == "call" and event.get("action"))
    count = sum(event.get("omitted_events", 1) for event in events)
    excerpt = dict(calls=dict(actions), events=[], omitted_events=count)
    if len(encode(excerpt)) > limit:
        excerpt.pop("calls")
    if len(encode(excerpt)) > limit:
        return "[]" if limit >= 2 else "0"

    indexed = [(index, event) for index, event in enumerate(events) if "trace_index" in event]
    # A failed or successful edit and its outcome carry more information than
    # another inspection. Keep the first event in each group before repeats.

    def group(event):
        return event.get("action"), event.get("phase"), event.get("ok")

    first = {}
    for index, event in indexed:
        first.setdefault(group(event), index)
    priority = sorted(
        indexed,
        key=lambda entry: (
            entry[0] != first.get(group(entry[1])),
            entry[1].get("action") not in ("edit", "check"),
            not entry[1].get("action"),
            entry[0],
        ),
    )
    retained = {}
    for index, event in priority:
        core = {key: event[key] for key in ("trace_index", "phase", "tool", "action", "ok") if key in event}
        linked = dict(core, call_id=event["call_id"]) if "call_id" in event else core
        detail = {key: event[key] for key in ("file_path", "path", "command") if key in event}
        for entry in (dict(linked, **detail), linked, core):
            trial = retained.copy()
            trial[index] = entry
            value = dict(excerpt, events=[trial[k] for k in sorted(trial)], omitted_events=count - len(trial))
            if len(encode(value)) <= limit:
                retained, excerpt = trial, value
                break
    return encode(excerpt)


class TraceComparisonDiagnose(ComponentDiagnose):
    """Operate on scored, identifiable trace pairs from the selected Train batch."""

    implementation_dependencies = (
        ComponentDiagnose,
        _TraceEvidenceDiagnoser,
        scored_trace,
        tool_actions,
        trace_excerpt,
    )

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        config = dict(config)
        reference = config.pop("reference", None)
        normalized = super().normalize_config(config, base_dir=base_dir)
        if reference is None:
            return dict(normalized, reference=None)
        if not isinstance(reference, dict) or set(reference) - {"historical_parent"} != {
            "run_id",
            "evaluation_id",
            "snapshot_id",
            "items",
        }:
            raise ValueError("Expected an identified DSH Train reference")
        for key in ("run_id", "evaluation_id", "snapshot_id"):
            if not isinstance(reference[key], str) or not reference[key]:
                raise ValueError("Missing DSH reference identity: " + key)
        if not isinstance(reference["items"], list) or not reference["items"]:
            raise ValueError("Expected scored DSH Train reference items")
        if "historical_parent" in reference:
            history = reference["historical_parent"]
            invalid_history = "Expected an identified historical JiuwenSwarm Train reference"
            identity_fields = ("run_id", "evaluation_id", "snapshot_id")
            if not isinstance(history, dict) or set(history) != {*identity_fields, "items"}:
                raise ValueError(invalid_history)
            valid_identity = all(isinstance(history[key], str) and history[key] for key in identity_fields)
            if not valid_identity or not isinstance(history["items"], list) or not history["items"]:
                raise ValueError(invalid_history)
        return dict(normalized, reference=reference)

    def __init__(self, **config):
        super().__init__(**config)
        if config["reference"] is None:
            raise ValueError("Trace comparison requires a prepared DSH reference")
        self.reference = {key: config["reference"][key] for key in ("run_id", "evaluation_id", "snapshot_id")}
        self.historical = {}
        self.items = {}
        for item in config["reference"]["items"]:
            identity = (item["task_id"], item["repetition"])
            if identity in self.items or item["evidence"]["snapshot_id"] != self.reference["snapshot_id"]:
                raise ValueError("Duplicate or mismatched DSH reference item")
            self.items[identity] = item
        history = config["reference"].get("historical_parent")
        if history is not None:
            for item in history["items"]:
                identity = (item["task_id"], item["repetition"])
                expected = self.items.get(identity)
                if identity in self.historical or expected is None:
                    raise ValueError("Historical JiuwenSwarm Train identity differs from the DSH pair")
                if (
                    item["content_id"] != expected["content_id"]
                    or item["evidence"]["snapshot_id"] != history["snapshot_id"]
                ):
                    raise ValueError("Historical JiuwenSwarm Train identity differs from the DSH pair")
                self.historical[identity] = dict(
                    item["evidence"], run_id=history["run_id"], evaluation_id=history["evaluation_id"]
                )
            if self.historical.keys() != self.items.keys():
                raise ValueError("Historical JiuwenSwarm Train evidence does not cover the DSH pairs")

    def diagnose(self, parent, rollout, ctx):
        mapping = self.mapping(parent.files)
        ctx.record("component-map", dict(parent=parent.snapshot_id, components=mapping))
        evidence = self.paired_evidence(parent, rollout, ctx)
        result = _TraceEvidenceDiagnoser(mapping).diagnose(
            parent,
            dict(split="train", snapshot_id=parent.snapshot_id, items=evidence),
            _context(ctx, mapping),
        )
        if any(not finding.task_ids for finding in result.findings):
            raise InvalidOperatorOutput("Each trace comparison finding must cite a Train pair")
        return result

    def paired_evidence(self, parent, rollout, ctx):
        if rollout["split"] != "train" or rollout["snapshot_id"] != parent.snapshot_id:
            raise ValueError("Trace comparison requires the selected parent's Train rollout")
        content_ids = dict(rollout["conditions"]["tasks"])
        evidence, missing = [], []
        side_count = 3 if self.historical else 2
        budget = self.policy["max_evidence_chars"] // max(1, side_count * len(rollout["items"]))
        for item in rollout["items"]:
            task, repetition = item["task_id"], item["repetition"]
            content_id = content_ids[task]
            reference = self.items.get((task, repetition))
            jiuwen = scored_trace(item, backend="jiuwenswarm", content_id=content_id)
            if reference is None or reference["content_id"] != content_id or not jiuwen:
                missing.append(dict(task_id=task, repetition=repetition, reason="missing_scored_pair"))
                continue
            sides = dict(
                jiuwenswarm=dict(
                    jiuwen,
                    run_id=rollout["run_id"],
                    evaluation_id=rollout["evaluation_id"],
                    grade=dict(
                        evaluation_id=rollout["evaluation_id"],
                        task_id=task,
                        repetition=repetition,
                        resolved=jiuwen["resolved"],
                    ),
                ),
                dsh=dict(
                    reference["evidence"],
                    run_id=self.reference["run_id"],
                    evaluation_id=self.reference["evaluation_id"],
                ),
            )
            if self.historical:
                sides["historical_jiuwenswarm"] = self.historical[(task, repetition)]
            evidence.append(
                dict(
                    task_id=task,
                    content_id=content_id,
                    repetition=repetition,
                    **{
                        name: dict(value, events=trace_excerpt(value["events"], max(1, budget)))
                        for name, value in sides.items()
                    },
                )
            )
        ctx.record("trajectory-pairs", dict(reference=self.reference, pairs=evidence, missing=missing))
        if missing or not evidence:
            raise ValueError("Train batch lacks complete scored trace pairs")
        return evidence
