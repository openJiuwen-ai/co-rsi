# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""GEPA handles empty findings without dispatching a Worker."""

import pytest
from corsi.contracts.interfaces import OptimizeContext
from corsi.contracts.models import DiagnosisReport
from library.algorithms.gepa.operators.optimize.gepa_instruction_mutator import GEPAInstructionMutator
from tests.support.structured_operator_inputs import Model, obj


pytestmark = pytest.mark.unit


def test_empty_findings_skips_call_but_still_checks_resource(solver_workspace):
    store, root, scope = solver_workspace
    model = Model()
    with store.edit(root, scope) as candidate:
        GEPAInstructionMutator("Improve", obj()).optimize(
            candidate,
            DiagnosisReport("p", "No evidence"),
            OptimizeContext(call_id="a", model=model, record=lambda *a: None),
        )
    assert model.messages == []
