# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

import json

import pytest

from corsi.contracts.interfaces import OptimizeContext
from corsi.contracts.models import DiagnosisReport
from corsi.contracts.validation import InvalidOperatorOutput
from library.algorithms.opro.operators.optimize.opro_text import OPROTextOptimizer


@pytest.mark.parametrize(
    "response",
    [
        '{"main.py":"replacement","main.py":"duplicate"}',
        '{"main.py":"replacement","outside.txt":"unexpected"}',
        '{"main.py":0}',
        '{"main.py":"\\ud800"}',
        '{}',
    ],
)
def test_model_must_return_complete_valid_collection(solver_workspace, monkeypatch, response):
    store, root, scope = solver_workspace
    monkeypatch.setattr("library.algorithms.opro.operators.optimize.opro_text.invoke",
                        lambda *_: response)
    diagnosis = DiagnosisReport(root.snapshot_id, json.dumps(dict(baseline_texts={"main.py": "before"})))
    with store.edit(root, scope) as candidate:
        before = candidate.read_bytes("main.py")
        with pytest.raises(InvalidOperatorOutput):
            OPROTextOptimizer("Improve").optimize(candidate, diagnosis, OptimizeContext(call_id="a"))
        assert candidate.read_bytes("main.py") == before
