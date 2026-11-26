# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Behavior evidence for registered Codex resources, subprocess and Responses wire."""

from corsi.run.experiment import plan_experiment
from tests.support.paths import PROJECT


def test_codex_filter_only_requires_visible_resources(tmp_path):
    plan = plan_experiment(
        PROJECT / "tests/fixtures/evolution/codex-searchqa.yaml",
        tmp_path / "input",
    )
    binding = plan["recipe"]["orchestrator"]["operators"]["filter"]
    required = binding["config"]["required_entries"]
    assert "python_core/__init__.py" not in required
    assert "python_core/loop.py" not in required  # Full validation belongs to candidate_check.
    assert required["AGENTS.md"] is True
    assert required["config.toml"] is True
    assert binding["name"] == "CodexGuard"
