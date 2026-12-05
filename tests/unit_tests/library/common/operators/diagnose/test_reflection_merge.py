# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Resource policy, edits, Train projection and frozen resource integrity."""

import json

import pytest

from corsi.adapters.workers.client import AgentClient
from corsi.contracts.models import FileState, ScopeSpec
from corsi.contracts.validation import InvalidOperatorOutput
from corsi.substrate.storage.scope_guard import ScopeGuard
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot
from library.common.operators.diagnose.resource_evolution import SkillFastDiagnose
from library.common.operators.optimize.resource_evolution import SkillFastOptimize
from tests.unit_tests.library.common.operators.resource_responses import Model, context, edit
from tests.support.liteagent_http import provider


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


@pytest.mark.parametrize(
    "fault,reason",
    [
        ("missing_usage", "Missing provider usage"),
        ("content_filter", "Model generation did not complete: content_filter"),
    ],
)
def test_reflection_rejects_failed_liteagent_receipt(tmp_path, monkeypatch, fault, reason):
    store = SnapshotStore(tmp_path / "run", FileRules(lambda _: True, "test"))
    root = store.save(build_snapshot({"skills/main.md": FileState(b"Initial")}))
    parent = store.view(root, ScopeGuard(ScopeSpec(["skills/**"])))
    train = dict(
        split="train", snapshot_id=root.snapshot_id,
        items=[dict(task_id="train-0", status="graded", scores={"correct": 0})],
    )
    records = {}
    # A valid patch makes the usage policy the only reason to reject this reply.
    patch = json.dumps(dict(edits=[edit()]))

    def transform(response):
        (choice,) = response["choices"]
        if fault == "missing_usage":
            response.pop("usage")
            choice["message"]["content"] = patch
        else:
            choice.update(
                finish_reason="content_filter", message={"role": "assistant", "content": None}
            )

    with provider(transform=transform) as (llm, requests):
        monkeypatch.setenv("OPENAI_API_KEY", llm["api_key"])
        monkeypatch.setenv("OPENAI_BASE_URL", llm["base_url"])
        monkeypatch.setenv("WORKER_MODEL_NAME", "worker-test")
        client = AgentClient(
            model_env="WORKER_MODEL_NAME", model_api="chat_completions",
            max_turns=1, llm_max_retries=1,
        )
        with pytest.raises(InvalidOperatorOutput, match=reason):
            SkillFastDiagnose().diagnose(parent, train, context(client, records))
    (request,) = requests
    assert request["model"] == "worker-test" and not request.get("tools")
    (receipt,) = [record for record in records.values() if "agent_usage" in record]
    assert receipt["agent_usage"]["call_count"] == 1
    assert not receipt["agent_usage"]["complete"]
    (worker_record,) = receipt["records"]
    (call,) = worker_record["raw_usage"]["model_calls"]
    assert call["status_code"] == 200 and call["error"] == reason
    assert call["finish_reason"] == ("stop" if fault == "missing_usage" else fault)
    (failure,) = [record for key, record in records.items() if key.endswith("-error")]
    assert failure["kind"] == "InvalidOperatorOutput"
