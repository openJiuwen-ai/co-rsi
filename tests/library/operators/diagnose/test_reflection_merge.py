# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Resource policy, edits, Train projection and frozen resource integrity."""

import json

from corsi.contracts.models import FileState, ScopeSpec
from corsi.substrate.storage.scope_guard import ScopeGuard
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot
from library.operators.diagnose.resource_evolution import SkillFastDiagnose
from library.operators.optimize.resource_evolution import SkillFastOptimize
from tests.support.resource_policy import Model, context, edit


def test_reflection_merge_rank_keeps_train_only_and_unique_artifacts(tmp_path):
    def proposal(count):
        return json.dumps(dict(edits=[edit(content=f"Rule {i}") for i in range(count)]))

    model = Model([proposal(2), proposal(2), proposal(4), '{"selected_indices":[0,2]}'])
    records = {}
    ctx = context(model, records)
    store = SnapshotStore(tmp_path / "run", FileRules(lambda _: True, "test"))
    root = store.save(build_snapshot({"skills/main.md": FileState(b"Initial")}))
    rollout = dict(
        split="train",
        snapshot_id=root.snapshot_id,
        items=[
            dict(
                task_id=f"train-{i}",
                status="graded",
                scores=dict(correct=i),
                private="GATE_SECRET",
                calls=[
                    dict(
                        stage="execute",
                        result=dict(
                            output=dict(
                                task_prompt="TRAIN_PUBLIC", answer="response", private="TEST_SECRET"
                            )
                        ),
                    )
                ],
            )
            for i in (0, 1)
        ],
    )
    scope = ScopeGuard(ScopeSpec(["skills/**"]))
    diagnosis = SkillFastDiagnose(edit_budget=2).diagnose(store.view(root, scope), rollout, ctx)
    with store.edit(root, scope) as candidate:
        SkillFastOptimize(edit_budget=2).optimize(candidate, diagnosis, ctx)
        result = store.create_candidate(root, candidate)
    assert result.snapshot.files["skills/main.md"].content.count(b"Rule") == 2
    assert len(model.requests) == 4
    assert len([key for key in records if key.startswith("skill-") and key.endswith("-input")]) == 4
    sent = json.dumps(model.requests)
    assert "TRAIN_PUBLIC" in sent and "GATE_SECRET" not in sent and "TEST_SECRET" not in sent
    assert all(request["operation"] == "ask" for request in model.requests)
    assert all("ALWAYS be JSON strings" in request["instruction"] for request in model.requests[:3])
