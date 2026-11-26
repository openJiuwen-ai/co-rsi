# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Offline pair audit through prepared public experiment directories."""

import pytest

from tests.support.pair_archive import pair as pair

pytestmark = pytest.mark.unit


def test_cli_records_failure_instead_of_leaving_a_success_report(pair):
    import json

    from tools.verify_experiment_pair import main

    a, b = pair
    args = ["--baseline", str(a), "--candidate", str(b)]
    assert main(args) == 0
    (b / "input/source/skills/main/SKILL.md").write_text("incompatible resources")
    assert main(args) == 1
    proof = json.loads((b / "reports/pair-audit.json").read_text())
    assert proof["passed"] is False and proof["model_calls"] == 0
