# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Only the two-agent handoff and its failure boundaries; no model or NPU calls."""

import json
import os

import pytest


@pytest.mark.skipif(os.name != "posix", reason="Kernel imports require POSIX")
def test_external_usage_keeps_diagnose_and_optimize_stages(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from corsi.kernel.execution import worker_model

    for name, method in (("planning", "diagnose"), ("coding", "optimize"), ("legacy", None)):
        directory = tmp_path / name
        (directory / "artifacts").mkdir(parents=True)
        request = dict(execution_id=name)
        if method:
            request["method"] = method
        (directory / "request.json").write_text(json.dumps(request))
        (directory / "artifacts/agentic-usage.json").write_text(
            json.dumps(
                dict(
                    backend="workswarm",
                    model="default",
                    attempt_id="attempt",
                    parent_snapshot="parent",
                )
            )
        )
    records = {}
    monkeypatch.setattr(worker_model, "UsageRecorder", lambda archive: None)
    meter = SimpleNamespace(
        record=lambda call_id, ctx, *args, **kwargs: records.setdefault(call_id, ctx.stage)
    )
    worker_model.collect_usage(
        SimpleNamespace(directory=tmp_path), SimpleNamespace(run_id="run"), meter
    )
    assert records == {
        "planning:external-agent": "diagnose",
        "coding:external-agent": "optimize",
        "legacy:external-agent": "optimize",
    }
