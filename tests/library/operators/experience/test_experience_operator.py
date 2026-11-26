# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Experience must survive rejection/recovery and actually reach the next mutator."""

import os

import pytest

from tests.support.experience_operator_fixtures import make

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Managed Kernel requires POSIX")


@pytest.mark.usefixtures("direct_evaluation")
def test_invalid_model_summary_falls_back_without_changing_terminal(tmp_path):
    kernel, root = make(tmp_path, "model", response="x" * 1001)
    kernel.run(root)
    rows = kernel.archive.query(kind="experience_recorded")
    assert len(rows) == 2
    assert all(r["event"]["experience"]["summary_source"] == "facts_only_fallback" for r in rows)
    assert all(
        r["event"]["status"] == "rejected_gate"
        for r in kernel.archive.query(kind="attempt_finished")
    )
