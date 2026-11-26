# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Resource contracts, actual prompts and candidate edits for bundled methods."""

import json

import pytest

from corsi.contracts.interfaces import DiagnoseContext, OptimizeContext
from corsi.contracts.models import DiagnosisReport, ScopeView
from corsi.contracts.validation import InvalidOperatorOutput
from corsi.substrate.configuration import ConfigurationError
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


def test_empty_findings_skips_call_but_still_checks_resource(tmp_path):
    kernel, root = make_kernel(tmp_path)
    model = Model()
    with kernel.snapshots.edit(root, kernel.scope) as candidate:
        GEPAInstructionMutator("Improve", obj()).optimize(
            candidate,
            DiagnosisReport("p", "No evidence"),
            OptimizeContext(call_id="a", model=model, record=lambda *a: None),
        )
    assert model.messages == []


def test_opro_history_requests_use_existing_query_budget():
    class History:
        def __init__(self):
            self.requests = []

        def query(self, request):
            self.requests.append(request)
            return dict(content="[]", total_chars=2, next_offset=None)

    model = Model(
        dict(history_queries=[dict(kind="list")]),
        dict(summary="No comparable history", findings=[]),
    )
    history = History()
    result = OPROHistoryDiagnoser({"instructions": ["main.py"]}, obj()).diagnose(
        ScopeView("p", {"main.py": b"Instructions"}),
        report(),
        DiagnoseContext(call_id="a", model=model, record=lambda *a: None, history=history),
    )
    assert history.requests[0]["kind"] == "proposals"
    assert history.requests[1] == dict(kind="list")
    assert json.loads(result.summary)["analysis"] == "No comparable history"
    assert json.loads(model.messages[-1][1]["content"])["history_queries_remaining"] == 6
    with pytest.raises(ConfigurationError):
        OPROHistoryDiagnoser({"instructions": ["main.py"]}, obj(), history_enabled=False)


@pytest.mark.parametrize("dc,mc,kind,marker", METHODS)
def test_invalid_diagnosis_object_fails_before_model(dc, mc, kind, marker):
    model = Model()
    with pytest.raises(InvalidOperatorOutput):
        dc({"instructions": ["main.py"]}, obj(kind)).diagnose(
            ScopeView("p", {}),
            report(),
            DiagnoseContext(call_id="a", model=model, record=lambda *a: None),
        )
    assert model.messages == []
    wrong_kind = "instruction" if kind == "playbook" else "playbook"
    with pytest.raises(ConfigurationError):
        dc({"instructions": ["main.py"]}, obj(wrong_kind))
    with pytest.raises(ConfigurationError):
        mc("Improve", obj(wrong_kind))
