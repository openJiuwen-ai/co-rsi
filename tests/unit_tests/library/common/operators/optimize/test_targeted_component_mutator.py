# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json
from types import SimpleNamespace

import pytest

from corsi.contracts.interfaces import OptimizeContext
from corsi.contracts.models import DiagnosisReport, DiagnosticFinding
from corsi.contracts.validation import InvalidOperatorOutput
from library.common.operators.optimize.targeted_component_mutator import TargetedComponentMutator

pytestmark = pytest.mark.unit


class Workspace:
    def __init__(self):
        self.files = {"main.py": b"old", "other.py": b"unchanged"}

    def list_paths(self):
        return tuple(self.files)

    def access(self, path):
        return "editable" if path in self.files else "hidden"

    def read_bytes(self, path):
        return self.files[path]

    def write_bytes(self, path, content):
        self.files[path] = content


class Model:
    def __init__(self, operations):
        self.operations = operations
        self.data = None

    async def invoke(self, *, messages):
        self.data = json.loads(messages[1]["content"])
        return SimpleNamespace(content=json.dumps(dict(operations=self.operations)))


def test_target_scope_is_checked_before_any_operation_is_applied():
    workspace = Workspace()
    diagnosis = DiagnosisReport(
        "parent",
        "summary",
        (DiagnosticFinding("observed", "hypothesis", (), ("main.py",), ("solver",), ""),),
    )
    operations = [
        dict(op="write", path="main.py", content="new"),
        dict(op="write", path="other.py", content="bad"),
    ]
    model = Model(operations)
    artifacts = {}
    ctx = OptimizeContext(call_id="a", model=model, record=artifacts.__setitem__)
    mutator = TargetedComponentMutator("Improve", {"solver": ["main.py"]})
    with pytest.raises(InvalidOperatorOutput, match="exceeds"):
        mutator.optimize(workspace, diagnosis, ctx)
    assert workspace.files == {"main.py": b"old", "other.py": b"unchanged"}
    assert "mutation-error" in artifacts
    assert model.data["targets"] == ["main.py"]
    model.operations = operations[:1]
    mutator.optimize(workspace, diagnosis, ctx)
    assert workspace.files == {"main.py": b"new", "other.py": b"unchanged"}


def test_plain_diagnosis_does_not_silently_expand_to_all_files():
    with pytest.raises(InvalidOperatorOutput, match="structured"):
        TargetedComponentMutator("Improve", {"solver": ["main.py"]}).optimize(
            Workspace(), DiagnosisReport("parent", "plain"), OptimizeContext(call_id="a")
        )
