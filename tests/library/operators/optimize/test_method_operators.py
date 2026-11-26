# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Resource contracts, actual prompts and candidate edits for bundled methods."""

import json

import pytest

from corsi.contracts.interfaces import DiagnoseContext, OptimizeContext
from corsi.contracts.models import DiagnosisReport, DiagnosticFinding, ScopeView
from corsi.contracts.validation import InvalidOperatorOutput
from corsi.substrate.configuration import ConfigurationError
from library.operators._shared.optimization_object import normalize_object, read_object
from library.operators.diagnose.ace_reflection_diagnoser import ACEReflectionDiagnoser
from library.operators.diagnose.gepa_reflection_diagnoser import GEPAReflectionDiagnoser
from library.operators.diagnose.opro_history_diagnoser import OPROHistoryDiagnoser
from library.operators.optimize.ace_playbook_mutator import ACEPlaybookMutator
from library.operators.optimize.gepa_instruction_mutator import GEPAInstructionMutator
from library.operators.optimize.opro_instruction_mutator import OPROInstructionMutator
from tests.support.advanced_operators import report
from tests.support.method_operators_fixtures import Model, obj
from tests.support.operator_pipeline import make_kernel

METHODS = [
    (GEPAReflectionDiagnoser, GEPAInstructionMutator, "instruction", "GEPA"),
    (ACEReflectionDiagnoser, ACEPlaybookMutator, "playbook", "ACE"),
    (OPROHistoryDiagnoser, OPROInstructionMutator, "instruction", "OPRO"),
]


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


@pytest.mark.parametrize("dc,mc,kind,marker", METHODS)
@pytest.mark.parametrize("native", [False, True])
def test_method_prompts_and_real_candidate_edits(tmp_path, dc, mc, kind, marker, native):
    kernel, root = make_kernel(tmp_path)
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
        def query(self, request):
            return dict(content="[]", total_chars=2, next_offset=None)

    view = ScopeView("parent", {"main.py": old.encode()})
    result = dc({"instructions": ["main.py"]}, obj(kind)).diagnose(
        view,
        report(),
        DiagnoseContext(call_id="a", model=model, record=records.__setitem__, history=History()),
    )
    with kernel.snapshots.edit(root, kernel.scope) as candidate:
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
    "value",
    [
        None,
        {},
        dict(kind="code", paths=["x"]),
        dict(kind="instruction", paths=[]),
        dict(kind="instruction", paths=["../x"]),
        dict(kind="instruction", paths=["x", "x"]),
        dict(kind="instruction", paths="x"),
        dict(kind="instruction", paths=["x"], extra=True),
    ],
)
def test_bad_object_config(value):
    with pytest.raises(ConfigurationError):
        normalize_object(value, "instruction")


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


@pytest.mark.parametrize("paths", [["missing.md"], ["reference.txt"]])
def test_object_failure_precedes_mutation_model(tmp_path, paths):
    kernel, root = make_kernel(tmp_path)
    model = Model()
    with kernel.snapshots.edit(root, kernel.scope) as candidate:
        with pytest.raises(InvalidOperatorOutput):
            GEPAInstructionMutator("Improve", obj(paths=paths)).optimize(
                candidate,
                diagnosis(),
                OptimizeContext(call_id="a", model=model, record=lambda *a: None),
            )
    assert model.messages == []


@pytest.mark.parametrize(
    "ops",
    [
        [
            dict(op="write", path="main.py", content="Changed"),
            dict(op="write", path="new.md", content="extra"),
        ],
        [dict(op="delete", path="main.py")],
        [dict(op="write", path="main.py", content="")],
        [dict(op="replace", path="main.py", old_text="absent", new_text="x")],
    ],
)
def test_invalid_batch_does_not_apply_any_operation(tmp_path, ops):
    kernel, root = make_kernel(tmp_path)
    model = Model(dict(operations=ops))
    with kernel.snapshots.edit(root, kernel.scope) as candidate:
        before = candidate.read_bytes("main.py")
        with pytest.raises((InvalidOperatorOutput, RuntimeError)):
            GEPAInstructionMutator("Improve", obj()).optimize(
                candidate,
                diagnosis(),
                OptimizeContext(call_id="a", model=model, record=lambda *a: None),
            )
        assert candidate.read_bytes("main.py") == before


@pytest.mark.parametrize(
    "entries",
    [
        [],
        [dict(id="old", content="Changed")],
        [dict(id="new", content="New"), dict(id="old", content="Keep")],
    ],
)
def test_ace_cannot_remove_change_or_reorder_old_entries(tmp_path, entries):
    kernel, root = make_kernel(tmp_path)
    old = b'{"entries":[{"id":"old","content":"Keep"}]}'
    with kernel.snapshots.edit(root, kernel.scope) as candidate:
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


def test_object_must_be_declared_and_history_is_strict_boolean():
    with pytest.raises(ConfigurationError):
        GEPAReflectionDiagnoser({"instructions": ["other.md"]}, obj())
    with pytest.raises(ConfigurationError):
        GEPAReflectionDiagnoser({"instructions": ["main.py"]}, obj(), history_enabled=None)
