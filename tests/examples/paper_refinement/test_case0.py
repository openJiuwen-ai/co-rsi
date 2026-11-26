# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""case-0 fixture (I-03): planted defects present; L0 sees only the undefined citation; real compile ~4 pages."""

import json

import pytest

from tests.support.paper_inputs import case_files as load
from tests.support.paths import PROJECT

SCENARIO = PROJECT / "examples" / "paper_refinement"


DEFECTS = json.loads((SCENARIO / "case-0.defects.json").read_text(encoding="utf-8"))["defects"]


pytestmark = pytest.mark.unit


def test_layout_and_no_private_files_in_target():
    files = load()
    assert {
        "main.tex",
        "refs.bib",
        "evidence/numbers.json",
        "evidence/citations.json",
        "evidence/claims.json",
    } <= set(files)
    assert not any(p.startswith("private/") or "defects" in p for p in files)


@pytest.mark.parametrize("defect", DEFECTS, ids=lambda d: d["id"])
def test_planted_defects_present(defect):
    assert defect["snippet"] in load()[defect["path"]].decode()
