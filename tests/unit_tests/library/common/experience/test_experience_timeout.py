# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Experience must survive rejection/recovery and actually reach the next mutator."""

import json
import os

import pytest

from tests.unit_tests.library.common.experience.history_pipeline import make

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Managed Kernel requires POSIX")


class SlowExperience:
    def summarize(self, evidence, ctx):
        import time

        time.sleep(30)


@pytest.mark.parametrize("mode", ["facts", "model"])
def test_timeout_preserves_failed_terminal_and_uses_factual_summary(tmp_path, mode):
    from corsi.kernel.state.experience import recover_history
    from tests.support.operator_pipeline import spec

    kernel, root = make(tmp_path, mode)
    kernel.experience = dict(
        kernel.experience, operator=spec(__name__, "SlowExperience"), timeout=0.2
    )
    kernel.journal.event("attempt-0:start", "attempt_started", attempt_id="attempt-0")
    kernel.record_terminal("attempt-0", "failed", "PRIVATE_DIAGNOSTIC", parent=root.snapshot_id)
    recover_history(kernel)
    row = kernel.archive.query(kind="experience_recorded")[0]["event"]["experience"]
    assert row["summary_source"] == "facts_only_fallback" and row["status"] == "failed"
    assert row["evaluations"] == []
    assert "PRIVATE_DIAGNOSTIC" not in json.dumps(row)
    if mode == "model":
        assert kernel.meter.summary(purpose="experience")["unknown_call_counts"] == 1
