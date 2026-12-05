# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Task function ports publish Paper decisions and reports."""

from types import SimpleNamespace

import pytest

from corsi.contracts.validation import OperatorConfigurationError
from library.common.operators.gate.task_function import TaskFunctionGate


@pytest.mark.parametrize(
    "score,valid,dispersion,outcome,reason",
    [
        (4.0, 1.0, 0.0, "candidate_win", "accept;"),
        (3.0, 1.0, 0.0, "candidate_win", "reject:composite"),
        (4.0, 0.0, 0.0, "candidate_win", "abstain:l1_invalid"),
        (4.0, 1.0, 1.0, "candidate_win", "reject:dispersion"),
        (4.0, 1.0, 0.0, "tie", "reject:tie"),
        (4.0, 1.0, 0.0, "parent_win", "reject:parent_win"),
        (4.0, 1.0, 0.0, "position_conflict", "abstain:position_conflict"),
        (4.0, 1.0, 0.0, "invalid", "abstain:invalid"),
        (4.0, 1.0, 0.0, "skipped", "abstain:l2_skipped"),
        (float("nan"), 1.0, 0.0, "candidate_win", "invalid metric"),
    ],
)
def test_paper_gate_reports_admission_reason(score, valid, dispersion, outcome, reason):
    parent = dict(
        split="val",
        complete=True,
        metrics=dict(l1_composite=3.0, l1_valid=1.0, l1_dispersion_flag=0.0),
    )
    child = dict(
        split="val",
        complete=True,
        metrics=dict(l1_composite=score, l1_valid=valid, l1_dispersion_flag=dispersion),
    )
    ctx = SimpleNamespace(config={})
    paired = dict(outcome=outcome)
    gate = TaskFunctionGate(dict(module="examples.paper_refinement.gate", name="admit"))
    if score != score:
        with pytest.raises(OperatorConfigurationError):
            gate.decide_paired(child, parent, paired, ctx)
    else:
        decision = gate.decide_paired(child, parent, paired, ctx)
        assert decision.accepted is (reason == "accept;")
        assert decision.reason.startswith(reason)
        assert f'"l2": "{outcome}"' in decision.reason


@pytest.mark.parametrize("change_bibliography", [False, True])
def test_task_filter_reports_frozen_bibliography(change_bibliography, tmp_path):
    from tests.support.paths import PROJECT

    from library.common.operators.filter.task_function import TaskFunctionFilter

    root = PROJECT / "examples/paper_refinement/seed"
    files = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    parent = SimpleNamespace(files=files)
    child = SimpleNamespace(files=dict(files))
    if change_bibliography:
        child.files["refs.bib"] += b"\n% changed"
    parameters = dict(compile_latex=False, cache_dir=str(tmp_path))
    generic = TaskFunctionFilter(
        dict(module="examples.paper_refinement.checks", name="check_artifact"), parameters
    )
    import json

    decision = generic.check(parent, child, [], {}, None)
    report = json.loads(decision.reason)
    assert decision.accepted is not change_bibliography
    assert report["stage"] == ("surface" if change_bibliography else "passed")
    assert report["failures"] == (["surface: refs.bib differs from parent"] if change_bibliography else [])
