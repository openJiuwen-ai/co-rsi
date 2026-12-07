from __future__ import annotations

import json

import pytest

from corsi.contracts.models import DiagnosisReport, DiagnosticFinding
from library.algorithms.model_harness_rsi.operators.optimize.component_rca import ComponentOptimize
from library.common.operators._shared.file_operations import FileOperationError
from tests.unit_tests.library.common.operators.component_workspace import config, workspace
from tests.unit_tests.library.common.operators.resource_responses import Model, context


def test_component_optimize_retries_once_on_file_operation_error_with_clean_rollback(tmp_path) -> None:
    store, root, scope = workspace(tmp_path)
    # First batch partially touches prompts/system.md then fails on nonexistent old_text in runtime/agent.py;
    # second batch should see a clean rolled-back workspace and succeed cleanly.
    bad_batch = json.dumps(
        {
            "operations": [
                {"op": "write", "path": "runtime/agent.py", "content": "answer = 'dirty'\n"},
                {"op": "replace", "path": "runtime/agent.py", "old_text": "DOES_NOT_EXIST", "new_text": "x"},
            ]
        }
    )
    good_batch = json.dumps(
        {
            "operations": [
                {"op": "replace", "path": "runtime/agent.py", "old_text": "answer = 'old'", "new_text": "answer = 'fixed'"}
            ]
        }
    )
    model = Model([bad_batch, good_batch])
    recorded: dict = {}
    ctx = context(model, recorded)
    finding = DiagnosticFinding("obs", "hyp", ("t1",), ("runtime/agent.py",), ("code",), "")
    with store.edit(root, scope) as candidate:
        ComponentOptimize(**config(edit_budget=4)).optimize(
            candidate, DiagnosisReport(root.snapshot_id, "Train diag", (finding,)), ctx
        )
        assert candidate.read_bytes("runtime/agent.py") == b"answer = 'fixed'\n"
    assert "component-patch-retry" in recorded
    assert "component-patch-retry-succeeded" in recorded
    assert "Patch Retry Correction" in model.requests[1]["messages"][0]["content"]

    # If second retry also fails with FileOperationError, error propagates without corrupting workspace.
    model2 = Model([bad_batch, bad_batch])
    with store.edit(root, scope) as candidate:
        with pytest.raises(FileOperationError):
            ComponentOptimize(**config(edit_budget=4)).optimize(
                candidate, DiagnosisReport(root.snapshot_id, "Train diag", (finding,)), context(model2, {})
            )
        assert candidate.read_bytes("runtime/agent.py") == b"answer = 'old'\n"

