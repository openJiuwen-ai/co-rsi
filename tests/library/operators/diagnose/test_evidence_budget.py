# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Large early traces must not erase later tasks in model-visible evidence."""

import json
from copy import deepcopy
from types import SimpleNamespace

import pytest

from library.operators._shared.evidence import bounded_evidence, public_task_evidence
from library.operators.diagnose.component_rca import _train
from library.operators.diagnose.gepa_reflection_diagnoser import GEPAReflectionDiagnoser

pytestmark = pytest.mark.unit


def rollout(count=32):
    return dict(split="train", snapshot_id="parent", evaluation_id="train", items=[dict(
        task_id=f"task-{i}", status="graded", scores=dict(correct=0), calls=[dict(
            stage="execute", result=dict(output=dict(task_prompt=f"Question {i}",
                answer=f"Wrong {i}", error=None, trace=[dict(text='\\"\n中文' * 30000)],
                private_judge="DO_NOT_SEND")))]) for i in range(count)])


def test_component_and_opro_reserve_each_task_question_answer_and_valid_trace():
    source = rollout()
    before = deepcopy(source)
    result = _train(source, 30000)
    assert len(result["items"]) == 32
    for index, item in enumerate(result["items"]):
        output = item["outputs"][0]
        assert output["task_prompt"] == f"Question {index}"
        assert output["answer"] == f"Wrong {index}"
        assert json.loads(output["trace"]) is not None
        assert "truncated" in output["trace"]
        assert item["scores"] == dict(correct=0)
    assert source == before
    assert "DO_NOT_SEND" not in json.dumps(result)


def test_gepa_keeps_sampling_policy_and_late_task_evidence(monkeypatch):
    monkeypatch.setattr("library.operators.diagnose._method.MethodDiagnoser.prepare_input",
                        lambda *args: {})
    source = rollout(3)
    source["items"][0]["scores"]["correct"] = 1
    ctx = SimpleNamespace(config=dict(primary_metric="correct", population=json.dumps(dict(
        skip_perfect_score=True, max_evidence_chars=24000))))
    data = GEPAReflectionDiagnoser.__new__(GEPAReflectionDiagnoser).prepare_input(None, source, ctx)
    evidence = json.loads(data["rollout"]["evidence"])
    assert [i["task_id"] for i in evidence] == ["task-1", "task-2"]
    assert evidence[-1]["outputs"][0]["answer"] == "Wrong 2"
    assert data["rollout"]["evidence_truncated"] is True


@pytest.mark.parametrize("limit", [1, 2, 20, 1000, 24000])
def test_public_projection_is_valid_json_with_explicit_bounded_size(limit):
    text = bounded_evidence(public_task_evidence(rollout(3)["items"], {}), limit)
    json.loads(text)
    assert len(text) <= limit


def test_ace_real_invoke_receives_all_public_tasks(monkeypatch):
    from library.operators.diagnose.ace_playbook_reflector import ACEPlaybookReflector
    monkeypatch.setattr(ACEPlaybookReflector, "prepare_input", lambda *args: {})
    captured = []
    def invoke(ctx, name, prompt, data):
        captured.append(json.loads(data["evidence"]))
        return json.dumps(dict(root_cause_analysis="Inspect failures", bullet_tags=[]))
    monkeypatch.setattr("library.operators.diagnose.ace_playbook_reflector.invoke", invoke)
    operator = ACEPlaybookReflector.__new__(ACEPlaybookReflector)
    operator.optimization_object = dict(paths=["prompts/system.md"])
    ctx = SimpleNamespace(config=dict(ace=json.dumps(dict(max_evidence_chars=24000))),
                          inputs=dict(train_inputs={}), record=lambda *args: None)
    operator.diagnose(SimpleNamespace(snapshot_id="p", files={"prompts/system.md": b"Instructions"}),
                      rollout(3), ctx)
    assert [i["task_id"] for i in captured[0]] == ["task-0", "task-1", "task-2"]
    assert captured[0][-1]["outputs"][0]["answer"] == "Wrong 2"


@pytest.mark.parametrize("module,name", [
    ("ahe_debugger", "AHEDebugger"),
    ("gepa_reflection_diagnoser", "GEPAReflectionDiagnoser"),
    ("ace_playbook_reflector", "ACEPlaybookReflector"),
    ("component_rca", "ComponentDiagnose"),
    ("opro_history_diagnoser", "OPROHistoryDiagnoser"),
])
def test_shared_evidence_changes_invalidate_frozen_component_identity(monkeypatch, module, name):
    import importlib
    import inspect
    from pathlib import Path
    from corsi.kernel.component_identity import component_digest
    from library.operators._shared import evidence

    component = getattr(importlib.import_module("library.operators.diagnose." + module), name)
    source = inspect.getsourcefile(component)
    before = component_digest(component, source, {})
    dependency = Path(evidence.__file__).resolve()
    read_bytes = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda path: read_bytes(path) + (
        b"\n# Changed evidence behavior\n" if path.resolve() == dependency else b""))
    assert component_digest(component, source, {}) != before
