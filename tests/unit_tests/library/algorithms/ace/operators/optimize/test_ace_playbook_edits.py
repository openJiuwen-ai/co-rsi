# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""ACE playbook parsing, prompt handoff and append-only edits."""

import json
import pytest
from corsi.contracts.interfaces import DiagnoseContext, OptimizeContext
from corsi.contracts.models import DiagnosisReport, DiagnosticFinding, ScopeView
from corsi.contracts.validation import InvalidOperatorOutput
from library.common.operators._shared.optimization_object import read_object
from library.algorithms.ace.operators.diagnose.ace_reflection_diagnoser import ACEReflectionDiagnoser
from library.algorithms.ace.operators.optimize.ace_playbook_mutator import ACEPlaybookMutator
from tests.support.rollout_report import report
from tests.support.structured_operator_inputs import Model, obj


pytestmark = pytest.mark.unit


def diagnosis():
    return DiagnosisReport(
        "parent",
        "Improve reusable guidance",
        (
            DiagnosticFinding(
                "Train failure",
                "Missing instruction",
                ("t0",),
                ("main.py",),
                ("instructions",),
                "Limited evidence",
            ),
        ),
    )


@pytest.mark.parametrize("native", [False, True])
def test_method_prompts_and_real_candidate_edits(solver_workspace, native):
    dc, mc, kind, marker = (ACEReflectionDiagnoser, ACEPlaybookMutator, "playbook", "ACE")
    store, root, scope = solver_workspace
    old = (
        '{"entries":[{"id":"old","content":"Keep interfaces"}]}'
        if kind == "playbook"
        else "Follow interfaces."
    )
    new = (
        '{"entries":[{"id":"old","content":"Keep interfaces"},{"id":"new","content":"Check edge cases"}]}'
        if kind == "playbook"
        else "Follow interfaces. Check edge cases."
    )
    finding = dict(
        observation="Train failure",
        hypothesis="Missing guidance",
        task_ids=["t0"],
        paths=["main.py"],
        components=["instructions"],
        insufficient_evidence="Limited",
    )
    model = Model(
        dict(summary="Reflect", findings=[finding]),
        dict(operations=[dict(op="write", path="main.py", content=new)]),
        native=native,
    )
    records = {}

    class History:
        @staticmethod
        def query(request):
            return dict(content="[]", total_chars=2, next_offset=None)

    view = ScopeView("parent", {"main.py": old.encode()})
    result = dc({"instructions": ["main.py"]}, obj(kind)).diagnose(
        view,
        report(),
        DiagnoseContext(call_id="a", model=model, record=records.__setitem__, history=History()),
    )
    with store.edit(root, scope) as candidate:
        candidate.write_bytes("main.py", old.encode())
        mc("Improve instructions", obj(kind)).optimize(
            candidate, result, OptimizeContext(call_id="a", model=model, record=records.__setitem__)
        )
        assert candidate.read_bytes("main.py").decode() == new
    assert len(model.messages) == 2
    assert f"[{marker}: diagnose]" in model.messages[0][0]["content"]
    assert f"[{marker}: optimize]" in model.messages[1][0]["content"]
    payload = json.loads(model.messages[1][1]["content"])
    assert payload["optimization_object"] == obj(kind)
    assert payload["findings"][0]["paths"] == ["main.py"]
    assert records["mutation-input"]["messages"] == model.messages[1]


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"\xff",
        b"{}",
        b'{"entries":null}',
        b'{"entries":[{"id":"x","content":"a"},{"id":"x","content":"b"}]}',
        b'{"entries":[{"id":"x","content":""}]}',
        b'{"entries":[],"entries":[]}',
    ],
)
def test_invalid_playbook_contents(content):
    with pytest.raises(InvalidOperatorOutput):
        read_object({"main.py": content}, obj("playbook"))


def test_playbook_empty_entries_is_valid():
    assert read_object({"main.py": b'{"entries":[]}'}, obj("playbook"))["main.py"] == {
        "entries": []
    }


@pytest.mark.parametrize(
    "entries",
    [
        [],
        [dict(id="old", content="Changed")],
        [dict(id="new", content="New"), dict(id="old", content="Keep")],
    ],
)
def test_ace_cannot_remove_change_or_reorder_old_entries(solver_workspace, entries):
    store, root, scope = solver_workspace
    old = b'{"entries":[{"id":"old","content":"Keep"}]}'
    with store.edit(root, scope) as candidate:
        candidate.write_bytes("main.py", old)
        model = Model(
            dict(
                operations=[
                    dict(op="write", path="main.py", content=json.dumps(dict(entries=entries)))
                ]
            )
        )
        with pytest.raises(InvalidOperatorOutput, match="preserve"):
            ACEPlaybookMutator("Improve", obj("playbook")).optimize(
                candidate,
                diagnosis(),
                OptimizeContext(call_id="a", model=model, record=lambda *a: None),
            )
        assert candidate.read_bytes("main.py") == old
