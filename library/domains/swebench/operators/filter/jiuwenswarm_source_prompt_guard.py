# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Screen shared JiuwenSwarm identity prompt edits on the actual SWE-bench Target."""

import ast
import re

from corsi.contracts.interfaces import FilterOperator
from corsi.contracts.models import Decision
from corsi.contracts.validation import InvalidEvaluationResult
from corsi.views.swebench_trace import scored_execution
from library.algorithms.ahe.operators.filter.ahe_manifest_filter import check_manifest_paths
from library.common.operators.filter.resource_guard import (
    check_syntax,
    normalize_syntax_options,
    validate_syntax_options,
)

PROMPT_BUILDER = "sources/jiuwenswarm/jiuwenswarm/agents/harness/common/prompt/prompt_builder.py"
IDENTITY_FUNCTIONS = {"build_agent_identity_prompt", "_identity_prompt", "_task_execution_prompt"}


def _identity_functions(source):
    if source is None:
        return {}
    return {
        node.name: ast.dump(node)
        for node in ast.parse(source).body
        if isinstance(node, ast.FunctionDef) and node.name in IDENTITY_FUNCTIONS
    }


def _system_digest(item):
    execution, _ = scored_execution(item)
    if execution is None:
        return None
    for event in execution["output"].get("trace", ()):
        if event.get("type") == "model_usage" and event.get("agent_id") == "trusted-gateway":
            digest = (event.get("request_audit") or {}).get("system_behavior_sha256")
            return digest if isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest) else None
    return None


class JiuwenSourcePromptGuard(FilterOperator):
    implementation_dependencies = (
        check_syntax,
        check_manifest_paths,
        _identity_functions,
        _system_digest,
        scored_execution,
    )
    required_capabilities = ("probe",)

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return normalize_syntax_options(config)

    def __init__(self, required_entries=None, python_version=None):
        self.required_entries = required_entries or {}
        validate_syntax_options(self.required_entries, python_version)

    def check(self, parent, candidate, diff, rollout, ctx):
        syntax = check_syntax(parent, candidate, diff, required_entries=self.required_entries)
        if not syntax.accepted:
            return syntax
        if "declared_paths" in ctx.inputs:
            manifest = check_manifest_paths(ctx.inputs["declared_paths"], diff)
            if not manifest.accepted:
                return manifest
        if _identity_functions(parent.files.get(PROMPT_BUILDER)) == _identity_functions(
            candidate.files.get(PROMPT_BUILDER)
        ):
            return syntax

        if ctx.probe is None or rollout["snapshot_id"] != parent.snapshot_id or rollout["split"] != "train":
            raise InvalidEvaluationResult("Shared identity prompt screening requires the current Train rollout")
        original = next(
            (
                item
                for item in rollout["items"]
                if item["status"] == "graded" and item["repetition"] == 0 and _system_digest(item)
            ),
            None,
        )
        if original is None:
            raise InvalidEvaluationResult("Parent Train has no trusted system request observation")

        task_id = original["task_id"]
        probe = ctx.probe.run(candidate.snapshot_id, (task_id,))
        expected = dict(
            rollout["conditions"], tasks=[row for row in rollout["conditions"]["tasks"] if row[0] == task_id]
        )
        if (
            probe["snapshot_id"] != candidate.snapshot_id
            or probe["split"] != "train"
            or probe["conditions"] != expected
        ):
            raise InvalidEvaluationResult("Candidate system request probe conditions differ from Train")
        if probe["complete"] is not True:
            raise InvalidEvaluationResult(
                f"Candidate system request probe did not complete Train evaluation for {task_id}"
            )
        observed = None
        for item in probe["items"]:
            if item["task_id"] == task_id and item["status"] == "graded" and item["repetition"] == 0:
                observed = item
                break
        digest = _system_digest(observed) if observed else None
        if digest is None:
            raise InvalidEvaluationResult("Candidate Train probe has no trusted system request observation")
        if digest == _system_digest(original):
            return Decision(False, f"Shared identity prompt left the first model system message unchanged on {task_id}")
        return Decision(True, f"Shared identity prompt changed the first model system message on {task_id}")
