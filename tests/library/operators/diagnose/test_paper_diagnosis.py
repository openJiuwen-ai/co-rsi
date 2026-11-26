# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""PaperReviewDiagnoser / PaperSectionMutator / PaperPairedGate / registry (I-07; PAPER-V01, V02, V16, V19, V21)."""

import pytest

from corsi.contracts.models import SurfaceView
from corsi.contracts.validation import InvalidOperatorOutput
from library.operators.diagnose.paper import DIMENSIONS, PaperReviewDiagnoser
from library.operators.optimize.paper import PaperSectionMutator
from tests.support.paper_revision import CONCL, diagnose, finding

pytestmark = pytest.mark.unit


def test_diagnoser_input_components_and_acceptance_checks():
    result, model = diagnose(dict(summary="Make the conclusion consistent.", findings=[finding()]))
    assert result.findings[0].paths == (CONCL,) and result.findings[0].components == ("soundness",)
    assert result.summary.rstrip().splitlines()[-1].startswith("- ")
    assert "Acceptance checks:" in result.summary
    assert PaperSectionMutator.acceptance_checks(result.summary)  # mutator can read them back
    data = model.data
    assert set(data["components"]) == set(DIMENSIONS)
    assert data["components"]["clarity"][0] == "main.tex" and CONCL in data["components"]["clarity"]
    fb = data["section_feedback"][0]
    assert fb["section"] == "sections/introduction.tex" and list(fb["weakest_dimensions"]) == [
        "clarity",
        "overall",
    ]
    assert "Allowed citations" in data["evidence_whitelist"]


def test_diagnoser_keeps_model_checks_and_rejects_unknown_refs():
    summary = "Fix it.\n\nAcceptance checks:\n- the speedup matches\n"
    result, _ = diagnose(dict(summary=summary, findings=[finding()]))
    assert result.summary == summary
    for bad in (
        dict(paths=["private/defects.json"]),
        dict(components=["style"]),
        dict(task_ids=["gate:paper"]),
    ):
        with pytest.raises(InvalidOperatorOutput):
            diagnose(dict(summary="s", findings=[finding(**bad)]))


def test_diagnoser_config(tmp_path):
    cfg = PaperReviewDiagnoser.normalize_config({}, base_dir=tmp_path)
    assert cfg["components"] is None and cfg["main"] == "main.tex"
    fixed = PaperReviewDiagnoser(components={"clarity": [CONCL]})
    assert fixed.components_for(SurfaceView("p", {})) == {"clarity": [CONCL]}
    with pytest.raises(ValueError, match="main.tex"):
        PaperReviewDiagnoser().components_for(SurfaceView("p", {"x.tex": b""}))
