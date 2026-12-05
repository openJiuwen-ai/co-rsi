# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Recover a terminal experience record once across either commit boundary."""

import json
import os

import pytest

from tests.unit_tests.library.common.experience.history_pipeline import make

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Managed Kernel requires POSIX")


@pytest.mark.parametrize("boundary", ["experience:before", "experience:committed"])
def test_terminal_experience_recovery_at_commit_boundaries(tmp_path, boundary):
    from corsi.kernel.state.experience import recover_history

    kernel, root = make(tmp_path, "model")
    kernel.journal.event("attempt-0:start", "attempt_started", attempt_id="attempt-0")
    kernel.record_terminal("attempt-0", "no_change", "No diff", parent=root.snapshot_id)

    def crash(point):
        if point == boundary:
            raise RuntimeError("injected crash")

    kernel.checkpoint = crash
    with pytest.raises(RuntimeError, match="injected crash"):
        recover_history(kernel)

    def continue_at_checkpoint(_):
        return None

    kernel.checkpoint = continue_at_checkpoint
    recover_history(kernel)
    recover_history(kernel)
    assert len(kernel.archive.query(kind="experience_recorded")) == 1
    assert len((tmp_path / "summary-model.jsonl").read_text().splitlines()) == 1
    rows = (kernel.archive.directory / "experience/history.jsonl").read_text().splitlines()
    assert len(rows) == 1 and json.loads(rows[0])["evaluations"] == []
