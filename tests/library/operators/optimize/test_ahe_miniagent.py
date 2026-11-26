# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Built-in AHE editing preserves scope, manifest, atomicity and model budgets."""

import asyncio
import json
from types import SimpleNamespace

import pytest

from corsi.adapters.workers.client import AgentClient
from corsi.contracts.models import DiagnosisReport
from library.operators.optimize.ahe_miniagent_mutator import AHEMiniAgentMutator


@pytest.mark.parametrize("case", ["valid", "readonly", "new_file", "bad_manifest", "filtered"])
def test_delivery_is_validated_before_any_candidate_write(case, tmp_path):
    files = {"tools/a.py": b"old", "prompts/system.md": b"fixed"}
    after = dict(files, **{"tools/a.py": b"new"})
    if case == "readonly":
        after["prompts/system.md"] = b"changed"
    if case == "new_file":
        after["tools/new.py"] = b"new"
    editable = sorted(p for p in files if p.startswith("tools/"))
    changed = [p for p in after if files.get(p) != after[p]]
    manifest = dict(
        failure_evidence=["train-0"],
        root_cause="Train issue",
        targeted_fix="general correction",
        changes=[dict(path=p, fix_tasks=["train-0"], risk_tasks=[]) for p in changed],
    )
    requests, writes, records = [], [], {}

    async def invoke(**kwargs):
        requests.append(kwargs)
        return dict(
            output="invalid" if case == "bad_manifest" else json.dumps(manifest),
            files=after,
            error="model filtered" if case == "filtered" else None,
            agent_usage=dict(complete=True),
        )

    def write(path, content):
        writes.append(path)
        files[path] = content

    candidate = SimpleNamespace(
        list_paths=lambda: tuple(files),
        read_bytes=lambda p: files[p],
        access=lambda p: "editable" if p in editable else "readonly",
        write_bytes=write,
    )
    ctx = SimpleNamespace(
        model=SimpleNamespace(invoke=invoke),
        record=lambda k, v: records.update({k: v}),
        history=("GATE_PRIVATE_SENTINEL",),
        config=dict(scope=json.dumps(dict(editable_globs=editable))),
    )
    op = AHEMiniAgentMutator(
        objective="Improve from Train", optimization_object=dict(kind="harness")
    )
    if case in ("readonly", "new_file", "filtered"):
        with pytest.raises((ValueError, RuntimeError)):
            op.optimize(candidate, DiagnosisReport("root", "Train evidence"), ctx)
    else:
        op.optimize(candidate, DiagnosisReport("root", "Train evidence"), ctx)
    assert writes == (["tools/a.py"] if case == "valid" else [])
    instruction = requests[0]["instruction"]
    (tmp_path / "native-ahe-instruction.txt").write_text(instruction)
    assert "## Delivery" in instruction and "<MANIFEST>" in instruction
    assert "Train evidence" in instruction
    assert "WORKSPACE:" not in instruction
    assert "GATE_PRIVATE_SENTINEL" not in instruction
    assert requests[0]["editable"] == editable
    if case == "bad_manifest":
        assert "ahe-declined" in records


def test_edit_turn_budget_does_not_expand_diagnosis_budget(monkeypatch):
    seen = []

    def llm(config):
        seen.append((config["max_turns"], config["timeout"], config["model_env"]))
        return {}

    async def invoke_worker(self, llm, operation, instruction, files, editable):
        return {}

    monkeypatch.setattr("corsi.adapters.workers.client.native_llm", llm)
    monkeypatch.setattr(AgentClient, "_invoke_worker", invoke_worker)
    client = AgentClient(
        max_turns=1,
        timeout=600,
        model_env="WORKER_MODEL_NAME",
        edit_max_turns=30,
        edit_timeout=1200,
    )
    asyncio.run(client.invoke(operation="ask", instruction="Diagnose"))
    asyncio.run(client.invoke(operation="edit", instruction="Edit"))
    assert seen == [(1, 600, "WORKER_MODEL_NAME"), (30, 1200, "WORKER_MODEL_NAME")]
