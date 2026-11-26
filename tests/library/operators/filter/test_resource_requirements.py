# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Trusted YAML declarations and candidate resource boundaries."""

import pytest

from corsi.run.evolution import compile_policy
from corsi.run.experiment import load_legacy_experiment
from tests.support.paths import PROJECT

EXPERIMENT = PROJECT / "tests/fixtures/evolution/resources.yaml"


def test_filter_requirements_preserved_and_hidden_entries_not_required():
    # Exercise the compiler that resolves this fixture’s legacy Filter binding during migration.
    config = load_legacy_experiment(EXPERIMENT)["config"]
    config["evolution"].update(editable_components=["tool"], readonly_components=[], modules={})
    _, operators = compile_policy(config, [], config["agent"]["components"])
    assert operators["filter"]["name"] == "ResourceGuard"
    assert "prompts/system.md" not in operators["filter"]["config"].get("required_entries", {})
    config["orchestrator"]["operators"]["filter"] = dict(
        use="syntax_check", config=dict(required_entries={"tools/shell.py": True})
    )
    _, operators = compile_policy(config, [], config["agent"]["components"])
    assert operators["filter"]["config"]["required_entries"]["tools/shell.py"] is True
    config["orchestrator"]["operators"]["filter"] = dict(use="novelty_and_minibatch_guard")
    with pytest.raises(
        ValueError,
        match="Executable resource evolution requires syntax_check/ResourceGuard composition",
    ):
        compile_policy(config, [], config["agent"]["components"])
