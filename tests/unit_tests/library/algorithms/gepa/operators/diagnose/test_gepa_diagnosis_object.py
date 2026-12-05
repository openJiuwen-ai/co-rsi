# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""GEPA requires a valid visible instruction object."""

import pytest
from corsi.contracts.interfaces import DiagnoseContext
from corsi.contracts.models import ScopeView
from corsi.contracts.validation import InvalidOperatorOutput
from corsi.substrate.configuration import ConfigurationError
from library.algorithms.gepa.operators.diagnose.gepa_reflection_diagnoser import GEPAReflectionDiagnoser
from library.algorithms.gepa.operators.optimize.gepa_instruction_mutator import GEPAInstructionMutator
from tests.support.rollout_report import report
from tests.support.structured_operator_inputs import Model, obj


pytestmark = pytest.mark.unit


def test_invalid_diagnosis_object_fails_before_model():
    dc, mc, kind, marker = (GEPAReflectionDiagnoser, GEPAInstructionMutator, "instruction", "GEPA")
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
