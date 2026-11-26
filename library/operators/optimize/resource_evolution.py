# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Apply SkillOpt merges and bounded patches to editable resources."""

import json

from corsi.agents.components import validate_evolution_resources
from corsi.agents.registry import normalize_resource_validator, resource_validator
from corsi.contracts.interfaces import OptimizeOperator
from corsi.orchestration.worker_capability import ask_resource_worker
from corsi.substrate.configuration import fields, integer, text
from library.operators._shared.resource_strategy import _ask, _evidence, _SkillConfig
from library.operators.optimize import skill_patch
from library.operators.optimize.direct_llm_patch import apply_operations, parse_operations

FILE_REPLY = """Reply with exactly one balanced JSON object, with no characters after its closing brace.
Example shape only: {"operations":[{"op":"write","path":"skills/main/SKILL.md","content":"general rules\\n"}]}
The operations array closes once, then the root object closes once. End the response immediately there.
Escape newlines and quotes inside content as JSON strings. Check the entire JSON structure before replying.
Return {"operations":[]} if no justified edit exists. Do not reproduce the example as an edit."""


def _visible(candidate):
    return {path: candidate.read_bytes(path).decode("utf-8") for path in candidate.list_paths()}


class SkillFastOptimize(_SkillConfig, OptimizeOperator):
    def optimize(self, candidate, diagnosis, ctx):
        value = skill_patch.document(diagnosis.summary)
        if value.get("schema") != "corsi.skill-fast.v1":
            raise ValueError("Invalid Skill diagnosis")
        files = _visible(candidate)
        if any(not path.startswith("skills/") for path in files):
            raise ValueError("Skill mutation received non-Skill resources")

        def merge(group, source):
            if not group:
                return []
            if len(group) == 1:
                return group[0]
            return skill_patch.parse(
                _ask(ctx, "skill-merge", dict(files=files, kind=source, patches=group)),
                source if source in ("failure", "success") else "",
            )

        merged = []
        for source in ("failure", "success"):
            group = value["proposals"][source]
            while len(group) > 1:
                width = self.config["merge_batch_size"]
                group = [
                    merge(group[start : start + width], source)
                    for start in range(0, len(group), width)
                ]
            if group:
                merged.append(group[0])
        edits = merge(merged, "failure_first")
        if len(edits) > self.config["edit_budget"]:
            reply = _ask(
                ctx,
                "skill-rank",
                dict(
                    files=files,
                    edits=edits,
                    budget=self.config["edit_budget"],
                    instruction="Return JSON selected_indices: distinct zero-based edit indices, at most budget. Prioritize failure fixes.",
                ),
            )
            edits = [
                edits[i] for i in skill_patch.ranked(reply, len(edits), self.config["edit_budget"])
            ]
        # Reparse persisted proposals too; do not trust an internal JSON boundary to grant paths.
        edits = skill_patch.parse(json.dumps(dict(edits=edits)))
        after = skill_patch.apply(files, edits, self.config["edit_budget"])
        for path, content in after.items():
            if path not in files or content != files[path]:
                candidate.write_bytes(path, content.encode("utf-8"))
        ctx.record("skill-patch", dict(edits=edits))


class BoundedPatchOptimize(OptimizeOperator):
    retry_safe = False
    required_capabilities = ("model",)

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        options = dict(config)
        reference = options.pop("resource_validator", None)
        policy = fields(
            options,
            dict(
                edit_budget=4,
                max_evidence_chars=30000,
                modules={},
                objective="Improve general task solving using Train evidence; never hardcode answers.",
            ),
        )
        validate_evolution_resources(
            dict(policy, editable_components=["prompt", "skill"], readonly_components=[])
        )
        integer(policy["edit_budget"], "edit_budget", 1)
        integer(policy["max_evidence_chars"], "max_evidence_chars", 1)
        text(policy["objective"], "objective")
        if reference is not None:
            policy["resource_validator"] = normalize_resource_validator(reference)
        return policy

    def __init__(self, **config):
        self.config = self.normalize_config(config, base_dir=None)

    def optimize(self, candidate, diagnosis, ctx):
        from library.operators.optimize.direct_llm_patch import PROMPT_TEMPLATE

        files = [
            dict(path=path, access=candidate.access(path), content=content)
            for path, content in _visible(candidate).items()
        ]
        data = dict(
            objective=self.config["objective"],
            files=files,
            edit_budget=self.config["edit_budget"],
            train=_evidence(json.loads(diagnosis.summary), self.config["max_evidence_chars"]),
        )
        ctx.record("bounded-input", data)
        reply = ask_resource_worker(
            ctx, PROMPT_TEMPLATE + "\n" + FILE_REPLY + "\n" + json.dumps(data, ensure_ascii=False)
        )["output"]
        ctx.record("bounded-response", dict(output=reply))
        operations = parse_operations(reply)
        if len(operations) > self.config["edit_budget"]:
            raise ValueError("File patch exceeds edit budget")
        # Validate every path before applying, including operations creating new files.
        for operation in operations:
            if candidate.access(operation["path"]) != "editable":
                raise ValueError("File patch targets a non-editable resource")
            if operation["path"] == "agent.yaml":
                if operation["op"] != "write":
                    raise ValueError(
                        "agent.yaml must be replaced with a complete resource configuration"
                    )
                resource_validator(self.config.get("resource_validator"))(operation["content"])
        apply_operations(candidate, operations)


# Deprecated class imports.
