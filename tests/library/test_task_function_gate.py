# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""The generic port preserves task-owned original paper decisions."""

from types import SimpleNamespace

import pytest

from corsi.contracts.validation import OperatorConfigurationError
from library.operators.gate.paper import PaperPairedGate
from library.operators.gate.task_function import TaskFunctionGate


@pytest.mark.parametrize(
    "score,valid,dispersion,outcome",
    [
        (4.0, 1.0, 0.0, "candidate_win"),
        (3.0, 1.0, 0.0, "candidate_win"),
        (4.0, 0.0, 0.0, "candidate_win"),
        (4.0, 1.0, 1.0, "candidate_win"),
        (4.0, 1.0, 0.0, "tie"),
        (4.0, 1.0, 0.0, "parent_win"),
        (4.0, 1.0, 0.0, "position_conflict"),
        (4.0, 1.0, 0.0, "invalid"),
        (4.0, 1.0, 0.0, "skipped"),
        (float("nan"), 1.0, 0.0, "candidate_win"),
    ],
)
def test_paper_admission_matches_original(score, valid, dispersion, outcome):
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
        assert gate.decide_paired(child, parent, paired, ctx) == PaperPairedGate().decide_paired(
            child, parent, paired, ctx
        )


@pytest.mark.parametrize("change_bibliography", [False, True])
def test_task_filter_matches_original(change_bibliography, tmp_path):
    from pathlib import Path

    from library.operators.filter.paper import PaperIntegrityGuard
    from library.operators.filter.task_function import TaskFunctionFilter

    root = Path(__file__).resolve().parents[2] / "examples/paper_refinement/case-0"
    files = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    parent = SimpleNamespace(files=files)
    child = SimpleNamespace(files=dict(files))
    if change_bibliography:
        child.files["refs.bib"] += b"\n% changed"
    parameters = dict(compile=False, cache_dir=str(tmp_path))
    generic = TaskFunctionFilter(
        dict(module="examples.paper_refinement.checks", name="check_artifact"), parameters
    )
    expected = PaperIntegrityGuard(**parameters).check(parent, child, [], {}, None)
    assert generic.check(parent, child, [], {}, None) == expected
