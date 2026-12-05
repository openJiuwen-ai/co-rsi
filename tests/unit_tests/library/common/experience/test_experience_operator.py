# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Experience must survive rejection/recovery and actually reach the next mutator."""

import os

import pytest

from tests.unit_tests.library.common.experience.history_pipeline import make

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Managed Kernel requires POSIX")


@pytest.mark.usefixtures("direct_evaluation")
def test_invalid_model_summary_falls_back_without_changing_terminal(tmp_path):
    kernel, root = make(tmp_path, "model", response="x" * 1001, max_attempts=1)
    before_summary = []

    def capture_terminal(boundary):
        if boundary == "experience:before":
            before_summary.append(kernel.archive.get("attempt-0:terminal"))

    kernel.checkpoint = capture_terminal
    kernel.run(root)
    (experience,) = kernel.archive.query(kind="experience_recorded")
    assert experience["event"]["experience"]["summary_source"] == "facts_only_fallback"
    (terminal,) = before_summary
    assert terminal["event"]["status"] == "rejected_gate"
    assert kernel.archive.query(kind="attempt_finished") == [terminal]
    assert len((tmp_path / "summary-model.jsonl").read_text().splitlines()) == 1
