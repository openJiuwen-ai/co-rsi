# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Reflect on deterministic Train minibatches for SkillOpt."""

import json

from corsi.contracts.interfaces import DiagnoseOperator
from corsi.contracts.models import DiagnosisReport
from library.common.operators._shared.resource_strategy import _ask, _evidence, _SkillConfig
from library.common.operators.optimize import skill_patch


class SkillFastDiagnose(_SkillConfig, DiagnoseOperator):
    def diagnose(self, parent, rollout, ctx):
        if rollout["split"] != "train" or rollout["snapshot_id"] != parent.snapshot_id:
            raise ValueError("Skill reflection requires selected-parent Train feedback")
        files = {path: content.decode("utf-8") for path, content in parent.files.items()}
        if any(not path.startswith("skills/") for path in files):
            raise ValueError("Skill reflection received a non-Skill resource")
        failure_proposals, success_proposals = [], []
        proposals = {"failure": failure_proposals, "success": success_proposals}
        metric = ctx.config.get("primary_metric", "correct")
        rows = rollout["items"]
        size = self.config["reflection_minibatch_size"]
        for offset in range(0, len(rows), size):
            failures, successes = [], []
            for item in rows[offset:offset + size]:
                succeeded = (
                    item["status"] == "graded" and item["scores"].get(metric, 0) > self.config["success_threshold"]
                )
                # Deliberate projection: no grading artifacts, conditions, or private answers.
                outputs = []
                for call in item.get("calls", []):
                    if call.get("stage") != "execute":
                        continue
                    result = call.get("result")
                    output = result.get("output") if isinstance(result, dict) else None
                    if isinstance(output, dict):
                        outputs.append({key: output.get(key) for key in ("task_prompt", "answer", "error")})
                evidence = dict(
                    task_id=item["task_id"],
                    status=item["status"],
                    scores=item["scores"],
                    outputs=outputs,
                )
                destination = successes if succeeded else failures
                destination.append(evidence)
            for source, group, destination in (
                ("failure", failures, failure_proposals),
                ("success", successes, success_proposals),
            ):
                if group:
                    reply = _ask(
                        ctx,
                        "skill-reflect",
                        dict(
                            source=source,
                            files=files,
                            budget=self.config["edit_budget"],
                            evidence=_evidence(group, self.config["max_evidence_chars"]),
                        ),
                    )
                    edits = skill_patch.parse(reply, source)
                    if edits:
                        destination.append(edits)
        return DiagnosisReport(parent.snapshot_id, json.dumps(dict(schema="corsi.skill-fast.v1", proposals=proposals)))
