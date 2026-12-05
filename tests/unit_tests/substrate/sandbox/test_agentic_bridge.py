# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Validate Broker edit receipts before changing the candidate workspace."""

import base64

import pytest


@pytest.mark.parametrize("defect", ["stale", "overlap"])
def test_external_edit_bridge_rejects_invalid_results_before_writeback(tmp_path, monkeypatch, defect):
    from types import SimpleNamespace

    from corsi.substrate.sandbox.agentic import execute_edit

    root = tmp_path / "edit"
    (root / "workspace").mkdir(parents=True)
    (root / "state").mkdir()
    original = root / "workspace/main.py"
    original.write_text("before")
    records = {}
    context = SimpleNamespace(
        config={"run_id": "edit-test"},
        call_id="edit-task",
        record=lambda name, value: records.setdefault(name, value),
    )

    def execute(request):
        audit = base64.b64encode(b'{"violations":[],"records":[]}').decode()
        return dict(
            run_id=request["run_id"],
            execution_id="old-execution" if defect == "stale" else request["execution_id"],
            task_id=request["task_id"],
            cleanup_confirmed=True,
            result=dict(
                timed_out=False,
                exit_code=0,
                audit={"corsi-gateway-audit.json": audit},
                files={"workspace/main.py": "YWZ0ZXI=", "workspace/main.py/child": "YmFk"},
            ),
        )

    monkeypatch.setattr(
        "corsi.substrate.sandbox.agentic.client_from_environment", lambda: SimpleNamespace(execute=execute)
    )
    reason = "different sandbox execution" if defect == "stale" else "overlapping files"
    with pytest.raises(ValueError, match=reason):
        execute_edit(
            dict(timeout=20, sandbox=dict(image="test", gateway_ref="fixture")),
            dict(argv=["editor"], workspace=str(root / "workspace"), stdin=None),
            root,
            context,
        )
    assert original.read_text() == "before"
