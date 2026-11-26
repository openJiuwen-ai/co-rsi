# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""AHE bound MiniAgent edit delivery and prediction parsing."""

import dataclasses
import json

from corsi.contracts.interfaces import OptimizeOperator
from corsi.contracts.validation import InvalidOperatorOutput
from corsi.orchestration.worker_capability import invoke_worker
from corsi.substrate.configuration import fields
from library.operators.optimize.agentic_mutator import PLATFORM_DELIVERY_RULES
from library.operators.optimize.ahe_agentic_mutator import (
    AHE_MANIFEST_INSTRUCTIONS,
    AHEAgenticMutator,
    ManifestError,
    parse_manifest,
)

NATIVE_AHE_TASK = """Improve the supplied Harness using the objective and diagnosis. The editor receives the candidate files and their Scope separately.

## Platform delivery rules

{platform_rules}

## Objective

USER OBJECTIVE:
{objective}

## Evidence

Use the diagnosis to ground each change.

DIAGNOSIS:
{diagnosis}

## Delivery

Deliver the edited candidate files through the editor. Describe the changes in the final manifest.

{manifest_instructions}
"""


class AHEMiniAgentMutator(OptimizeOperator):
    retry_safe = False
    required_worker_backend = "miniagent"
    required_capabilities = ("model", "worker_edit")

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        value = fields(config, {}, ("objective", "optimization_object"))
        if value["optimization_object"] != dict(kind="harness"):
            raise ValueError("AHE editor requires a harness object")
        if not isinstance(value["objective"], str) or not value["objective"].strip():
            raise ValueError("AHE editor requires an objective")
        return value

    def __init__(self, **config):
        self.config = self.normalize_config(config, base_dir=None)

    def optimize(self, candidate, diagnosis, ctx):
        if ctx.model is None or ctx.record is None:
            raise ValueError("AHE editor requires metered model and artifact capabilities")
        before = {p: candidate.read_bytes(p) for p in candidate.list_paths()}
        scope = json.loads(ctx.config["scope"])
        editable = list(scope["editable_globs"])
        prompt = NATIVE_AHE_TASK.format(
            platform_rules=PLATFORM_DELIVERY_RULES,
            objective=self.config["objective"],
            diagnosis=json.dumps(dataclasses.asdict(diagnosis), ensure_ascii=False),
            manifest_instructions=AHE_MANIFEST_INSTRUCTIONS.strip(),
        )
        output, response = invoke_worker(
            ctx,
            "ahe-miniagent-edit",
            operation="edit",
            instruction=prompt,
            files=before,
            editable=editable,
            scope=scope,
            require_native=True,
            omit_files=True,
        )
        after = response.get("files")
        if not isinstance(after, dict) or any(not isinstance(v, bytes) for v in after.values()):
            raise InvalidOperatorOutput("Built-in AHE editor must deliver the complete byte tree")
        changed = sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p))
        if any(candidate.access(path) != "editable" for path in changed):
            raise InvalidOperatorOutput("AHE editor changed a non-editable file")
        try:
            if not changed:
                raise ManifestError("the harness was left unchanged")
            manifest = parse_manifest(output, changed)
        except ManifestError as exc:
            ctx.record("ahe-declined", dict(problem=str(exc)))
            return
        for path in changed:
            if path in after:
                candidate.write_bytes(path, after[path])
            else:
                candidate.delete(path)
        ctx.record("ahe-manifest", manifest)
