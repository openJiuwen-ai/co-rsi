# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Train-only Skill reflection, bounded patches and protected slow guidance."""

import json
import random

from corsi.contracts.interfaces import DiagnoseOperator, OptimizeOperator
from corsi.contracts.models import DiagnosisReport
from corsi.contracts.validation import InvalidOperatorOutput
from corsi.substrate.configuration import fields
from library.algorithms.skillopt.config import PLAN
from library.algorithms.skillopt.prompt_templates import load as load_prompt
from library.common.operators._shared.resource_strategy import RULES
from library.common.operators._shared.structured_prompt import invoke
from library.common.operators.optimize import skill_patch


class PatchError(ValueError):
    """A proposal protocol error, distinct from a Worker execution failure."""


def bounded(value, limit):
    text = json.dumps(value, ensure_ascii=False)
    return text if limit is None or len(text) <= limit else text[:limit] + "\n[truncated evidence]"


def prompt(name):
    # Keep upstream reasoning instructions; adapt only the multi-file transport.
    return load_prompt(name) + "\nCO-RSI transport: every edit must include path (a skills/ path).\n" + RULES


def patch_call(function, *args):
    try:
        return function(*args)
    except (ValueError, TypeError, KeyError) as exc:
        raise PatchError(str(exc)) from exc


def texts(files):
    result = {}
    for path, content in files.items():
        if not path.startswith("skills/"):
            raise ValueError("SkillOpt received a non-Skill resource")
        text = content.decode("utf-8")
        if "\0" in text:
            raise ValueError("SkillOpt requires UTF-8 text without NUL bytes")
        skill_patch.section(text)
        result[path] = text
    if not result:
        raise ValueError("SkillOpt requires at least one visible Skill file")
    return result


def evidence(report):
    """Project public Target outputs, never grader artifacts or private answers."""
    rows = []
    for item in report["items"]:
        outputs = []
        for call in item.get("calls", ()):
            if call.get("stage") == "execute":
                output = call.get("result", {}).get("output")
                if isinstance(output, dict):
                    outputs.append({key: output.get(key) for key in ("task_prompt", "answer", "error", "trace")})
        rows.append(dict(task_id=item["task_id"], status=item["status"], scores=item["scores"], outputs=outputs,
                         feedback=item.get("public_feedback", {}), failure_reason=item.get("reason", "")))
    return rows


class SkillOptDiagnose(DiagnoseOperator):
    implementation_dependencies = (load_prompt,)
    retry_safe = False
    required_capabilities = ("model",)
    train_only_context = True
    provided_plan_formats = (PLAN,)

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    def diagnose(self, parent, rollout, ctx):
        config, inputs = ctx.inputs["skillopt"], ctx.inputs
        files = texts(parent.files)
        phase = inputs["phase"]
        data = dict(schema=PLAN, phase=phase, meta_skill=inputs.get("meta_skill", ""))
        if phase == "fast":
            proposals = {source: [] for source in ("failure", "success")}
            rows, size = evidence(rollout), config["reflection_minibatch_size"]
            data["failure_summary"] = []
            try:
                for source in proposals:
                    grouped = []
                    for row in rows:
                        succeeded = (
                            row["status"] == "graded"
                            and row["scores"][ctx.config["primary_metric"]] > config["success_threshold"]
                        )
                        if succeeded == (source == "success"):
                            grouped.append(row)
                    random.Random(inputs.get("batch_seed", config["seed"]) + (source == "success")).shuffle(grouped)
                    for offset in range(0, len(grouped), size):
                        group = grouped[offset:offset + size]
                        reply = invoke(
                            ctx,
                            f"skillopt-reflect-{offset}-{source}",
                            prompt("analyst_error" if source == "failure" else "analyst_success"),
                            dict(
                                files=files,
                                evidence=bounded(group, config["max_evidence_chars"]),
                                step_buffer=inputs.get("step_buffer", []),
                                meta_skill=data["meta_skill"],
                                budget=config["edit_budget"],
                            ),
                        )
                        edits = patch_call(skill_patch.parse, reply, source)
                        summary = skill_patch.document(reply).get("failure_summary", [])
                        if source == "failure" and isinstance(summary, list):
                            data["failure_summary"].extend(summary)
                        if edits:
                            body = skill_patch.document(reply)
                            body = body.get("patch", body)
                            proposals[source].append(dict(
                                edits=edits[:config["edit_budget"]], reasoning=body.get("reasoning", "")))
                data["proposals"] = proposals
            except PatchError as exc:
                data["invalid_patch"] = str(exc)
        elif phase == "slow":
            comparison = inputs["comparison"]
            details = dict(
                previous=inputs["previous_files"],
                current=files,
                comparison=bounded(comparison, config["max_evidence_chars"]),
                previous_meta_skill=data["meta_skill"],
            )
            if config["use_meta_skill"]:
                reply = invoke(
                    ctx,
                    "skillopt-meta",
                    load_prompt("meta_skill"),
                    details,
                )
                data["meta_skill"] = string_field(reply, "meta_skill_content")
            if config["use_slow_update"]:
                reply = invoke(
                    ctx,
                    "skillopt-slow",
                    load_prompt("slow_update") + '\nCO-RSI output: return JSON {"guidance": '
                    '{"skills/path.md":"guidance text"}} for existing files instead of slow_update_content. '
                    'Do not include SLOW_UPDATE markers; the platform owns them.',
                    details,
                )
                guidance = skill_patch.document(reply).get("guidance")
                if not isinstance(guidance, dict) or any(
                    path not in files
                    or not isinstance(value, str)
                    or not value.strip()
                    or "\0" in value
                    or skill_patch.START in value
                    or skill_patch.END in value
                    for path, value in guidance.items()
                ):
                    raise InvalidOperatorOutput("SkillOpt slow guidance must map existing Skill paths to nonempty text")
                data["guidance"] = guidance
        else:
            raise InvalidOperatorOutput("Unknown SkillOpt phase")
        return DiagnosisReport(parent.snapshot_id, json.dumps(data, ensure_ascii=False))


def string_field(reply, name):
    value = skill_patch.document(reply).get(name)
    if not isinstance(value, str) or "\0" in value:
        raise InvalidOperatorOutput(f"SkillOpt requires text {name}")
    return value


class SkillOptOptimize(OptimizeOperator):
    implementation_dependencies = (load_prompt,)
    retry_safe = False
    required_capabilities = ("model",)
    train_only_context = True
    required_plan_format = PLAN

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    def optimize(self, candidate, diagnosis, ctx):
        data = skill_patch.document(diagnosis.summary)
        if data.get("schema") != PLAN:
            raise InvalidOperatorOutput("SkillOpt requires its reflection plan")
        config = ctx.inputs["skillopt"]
        files = texts({path: candidate.read_bytes(path) for path in candidate.list_paths()})
        if data.get("invalid_patch"):
            ctx.record("skillopt-patch", dict(edits=[], invalid_patch=data["invalid_patch"]))
            return
        if data["phase"] == "slow":
            after = dict(files)
            for path, content in data.get("guidance", {}).items():
                if path not in files or not isinstance(content, str):
                    raise InvalidOperatorOutput("Invalid SkillOpt slow guidance")
                if not content.strip() or "\0" in content:
                    raise InvalidOperatorOutput("Invalid SkillOpt slow guidance")
                if skill_patch.START in content or skill_patch.END in content:
                    raise InvalidOperatorOutput("Guidance cannot contain section markers")
                block = skill_patch.START + "\n" + content.strip() + "\n" + skill_patch.END
                old = skill_patch.section(files[path])
                separator = "\n" if files[path].endswith("\n") else "\n\n"
                after[path] = files[path].replace(old, block) if old else files[path] + separator + block + "\n"
        else:
            edits = []
            try:
                counter = 0

                def merge(group, source):
                    nonlocal counter
                    if len(group) < 2:
                        return group[0] if group else []
                    counter += 1
                    reply = invoke(
                        ctx,
                        f"skillopt-merge-{counter}",
                        prompt("merge_final" if source == "failure_first" else "merge_" + source),
                        dict(files=files, kind=source, patches=group, meta_skill=data.get("meta_skill", "")),
                    )
                    parsed = patch_call(skill_patch.parse, reply, source if source in ("failure", "success") else "")
                    body = skill_patch.document(reply)
                    body = body.get("patch", body)
                    return dict(edits=parsed, reasoning=body.get("reasoning", ""), merge_level=counter)

                merged = []
                for source in ("failure", "success"):
                    group = [patch if isinstance(patch, dict) else dict(edits=patch)
                             for patch in data["proposals"][source]]
                    while len(group) > 1:
                        width = config["merge_batch_size"]
                        group = [merge(group[i:i + width], source) for i in range(0, len(group), width)]
                    if group:
                        merged.append(group[0])
                consolidated = merge(merged, "failure_first")
                edits = consolidated["edits"] if consolidated else []
                if len(edits) > config["edit_budget"]:
                    reply = invoke(
                        ctx,
                        "skillopt-rank",
                        load_prompt("ranking"),
                        dict(files=files, edits=edits, budget=config["edit_budget"],
                             meta_skill=data.get("meta_skill", "")),
                    )
                    edits = [edits[i] for i in patch_call(skill_patch.ranked, reply, len(edits), config["edit_budget"])]
                edits = patch_call(skill_patch.parse, json.dumps(dict(edits=edits)))
                after = patch_call(skill_patch.apply, files, edits, config["edit_budget"])
                patch_call(lambda: {path: content.encode("utf-8") for path, content in after.items()})
                if any("\0" in content for content in after.values()):
                    raise PatchError("Skill text cannot contain NUL bytes")
                if any(candidate.access(path) != "editable" for path in after if after[path] != files.get(path)):
                    raise PatchError("Skill patch targets a non-editable path")
            except PatchError as exc:
                ctx.record("skillopt-patch", dict(edits=edits, invalid_patch=str(exc)))
                return
            ctx.record("skillopt-patch", dict(edits=edits))
        replacements = {path: content.encode("utf-8") for path, content in after.items() if content != files.get(path)}
        for path, content in replacements.items():
            candidate.write_bytes(path, content)
