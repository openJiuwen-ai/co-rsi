# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Trusted YAML declarations and candidate resource boundaries."""

import json

import pytest

from corsi.contracts.models import DiagnosisReport, FileState, ScopeSpec
from corsi.substrate.storage.scope_guard import ScopeGuard
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot
from library.common.operators.optimize.resource_evolution import BoundedPatchOptimize
from tests.unit_tests.library.common.operators.resource_responses import Model, context


def test_configuration_patch_rejected_before_any_write(tmp_path):
    store = SnapshotStore(tmp_path, FileRules(lambda _: True, "test"))
    root = store.save(
        build_snapshot(
            {"agent.yaml": FileState(b"tools: [shell]\n"), "skills/main.md": FileState(b"Empty")}
        )
    )
    response = json.dumps(
        dict(
            operations=[
                dict(op="write", path="skills/main.md", content="rule"),
                dict(op="write", path="agent.yaml", content="max_turns: 999\n"),
            ]
        )
    )
    with store.edit(root, ScopeGuard(ScopeSpec(["agent.yaml", "skills/**"]))) as candidate:
        with pytest.raises(ValueError, match="resource selections only"):
            BoundedPatchOptimize().optimize(
                candidate, DiagnosisReport(root.snapshot_id, "{}"), context(Model([response]), {})
            )
        assert candidate.read_bytes("skills/main.md") == b"Empty"
