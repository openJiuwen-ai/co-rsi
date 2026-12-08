# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""AHE bound LiteAgent edit delivery and prediction parsing."""

import dataclasses
import json

from corsi.contracts.interfaces import OptimizeOperator
from corsi.contracts.validation import InvalidOperatorOutput
from corsi.orchestration.worker_capability import invoke_worker
from corsi.substrate.configuration import fields, integer
from library.algorithms.ahe.operators.optimize.ahe_agentic_mutator import (
    AHE_MANIFEST_INSTRUCTIONS,
    ManifestError,
    parse_manifest,
)
from library.algorithms.ahe.operators.optimize.workspace_editor import (
    WORKSPACE_PROTOCOL,
    WorkspaceEditor,
    edit_workspace,
)
from library.common.operators._shared.evidence import bounded_evidence
from library.common.operators.optimize.agentic_mutator import PLATFORM_DELIVERY_RULES

NATIVE_AHE_TASK = (
    "Improve the supplied Harness using the objective and diagnosis. "
    """The editor receives the candidate files and their Scope separately.

## Platform delivery rules

{platform_rules}

## Objective

USER OBJECTIVE:
{objective}

## Workspace permissions

Editable paths or patterns: {editable_paths}
Read-only paths or patterns: {readonly_paths}

List workspace paths and read only the files needed for the diagnosis and edit.

## Evidence

Use the diagnosis to ground each change.
For grading-output changes, trace the observed execution fields to the artifact
submitted for grading. Target that path and preserve the transport protocol.

DIAGNOSIS:
{diagnosis}

## Delivery

Deliver the edited candidate files through the editor. Describe the changes in the final manifest.

{manifest_instructions}
"""
)


class AHELiteAgentMutator(OptimizeOperator):
    retry_safe = False
    implementation_dependencies = (WorkspaceEditor, edit_workspace, bounded_evidence)
    required_worker_backend = "liteagent"
    required_capabilities = ("model", "worker_edit")

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        config = dict(config)
        workspace_rounds = config.pop("workspace_rounds", None)
        workspace_diagnosis_chars = config.pop("workspace_diagnosis_chars", None)
        value = fields(config, {}, ("objective", "optimization_object"))
        if value["optimization_object"] != dict(kind="harness"):
            raise ValueError("AHE editor requires a harness object")
        if not isinstance(value["objective"], str) or not value["objective"].strip():
            raise ValueError("AHE editor requires an objective")
        if workspace_rounds is not None:
            integer(workspace_rounds, "workspace_rounds", 1)
            value["workspace_rounds"] = workspace_rounds
        if workspace_diagnosis_chars is not None:
            if workspace_rounds is None:
                raise ValueError("workspace_diagnosis_chars requires workspace_rounds")
            integer(workspace_diagnosis_chars, "workspace_diagnosis_chars", 1)
            value["workspace_diagnosis_chars"] = workspace_diagnosis_chars
        return value

    def __init__(self, **config):
        self.config = self.normalize_config(config, base_dir=None)

    def optimize(self, candidate, diagnosis, ctx):
        if ctx.model is None or ctx.record is None:
            raise ValueError("AHE editor requires metered model and artifact capabilities")
        scope = json.loads(ctx.config["scope"])
        editable = list(scope["editable_globs"])
        rounds = self.config.get("workspace_rounds")
        instructions = AHE_MANIFEST_INSTRUCTIONS.strip()
        if rounds is not None:
            instructions = WORKSPACE_PROTOCOL + instructions.replace(
                "return a final <MANIFEST> JSON </MANIFEST>, with nothing after it:",
                "put this object inside the manifest field:",
            )
        diagnosis_data = dataclasses.asdict(diagnosis)
        limit = self.config.get("workspace_diagnosis_chars")
        if limit is not None:
            try:
                summary = json.loads(diagnosis.summary)
            except ValueError:
                summary = diagnosis.summary
            diagnosis_data["summary"] = summary
            diagnosis_text = bounded_evidence(diagnosis_data, limit)
        else:
            diagnosis_text = json.dumps(diagnosis_data, ensure_ascii=False)
            if rounds is not None and len(diagnosis_text) > 10000:
                diagnosis_text = diagnosis_text[:10000] + "\n[Remaining diagnosis omitted from this edit request.]"
        prompt = NATIVE_AHE_TASK.format(
            platform_rules=PLATFORM_DELIVERY_RULES,
            objective=self.config["objective"],
            editable_paths=json.dumps(editable, ensure_ascii=False),
            readonly_paths=json.dumps(scope.get("readonly_globs", []), ensure_ascii=False),
            diagnosis=diagnosis_text,
            manifest_instructions=instructions,
        )
        if rounds is not None:
            output, changes = edit_workspace(candidate, ctx, prompt, rounds)
        else:
            output, changes = self._native_edit(candidate, ctx, prompt, editable, scope)
        return self._publish(candidate, ctx, output, changes, workspace_rounds=rounds)

    @staticmethod
    def _native_edit(candidate, ctx, prompt, editable, scope):
        before = {p: candidate.read_bytes(p) for p in candidate.list_paths()}
        output, response = invoke_worker(
            ctx,
            "ahe-liteagent-edit",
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
        return output, {p: after.get(p) for p in before.keys() | after.keys() if before.get(p) != after.get(p)}

    @staticmethod
    def _publish(candidate, ctx, output, changes, *, workspace_rounds=None):
        changed = sorted(changes)
        if any(candidate.access(path) != "editable" for path in changed):
            raise InvalidOperatorOutput("AHE editor changed a non-editable file")
        if not changed:
            ctx.record(
                "ahe-declined",
                dict(
                    problem="the harness was left unchanged",
                    attempt_reason=_no_edit_reason(output, workspace_rounds),
                ),
            )
            return
        try:
            manifest = parse_manifest(output)
        except ManifestError as exc:
            ctx.record("ahe-declined", dict(problem=str(exc)))
            return
        for path in changed:
            if changes[path] is not None:
                candidate.write_bytes(path, changes[path])
            else:
                candidate.delete(path)
        ctx.record("ahe-manifest", manifest)


def _no_edit_reason(output, workspace_rounds):
    # Workspace editing returns an empty reply only after exhausting its turn limit.
    if workspace_rounds is not None and not output:
        return f"The workspace editor reached its {workspace_rounds}-turn limit without an accepted final manifest."
    try:
        manifest = parse_manifest(output)
    except ManifestError as exc:
        return f"The editor delivered no changes and an invalid manifest ({exc})."
    except RecursionError:
        return "The editor delivered no changes and an invalid manifest (nesting is too deep)."
    if manifest["changes"]:
        return "The manifest declared edits and the delivered diff was empty."
    rationale = " ".join(manifest["targeted_fix"].split())[:240]
    rationale = rationale.encode("utf-8", errors="replace").decode("utf-8")
    return f"The editor declared no changes. {rationale}"
