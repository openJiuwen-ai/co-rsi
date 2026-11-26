# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""YAML scopes and actual native resource selection, independent of Skill names."""

from types import SimpleNamespace

import pytest


def test_patch_validation_uses_target_resource_schema_and_preserves_miniagent_default():
    from corsi.agents.registry import harness, resource_validator
    from library.operators.optimize._component_patch import _Patch

    files = {"agent.yaml": b"mode: agent.work.normal\ntools: []\nskills: []\n"}
    candidate = SimpleNamespace(
        list_paths=lambda: list(files),
        read_bytes=files.__getitem__,
        access=lambda p: "editable",
        write_bytes=lambda p, b: files.__setitem__(p, b),
    )
    revised = b"mode: agent.work.normal\ntools: [read_file]\nskills: [format_rules]\n"
    with pytest.raises(ValueError):
        _Patch(candidate, 1).write_bytes("agent.yaml", revised)
    patch = _Patch(
        candidate, 1, agent_validator=resource_validator(harness("jiuwenswarm").resource_validator)
    )
    patch.write_bytes("agent.yaml", revised)
    assert patch.commit() == ["agent.yaml"] and files["agent.yaml"] == revised
