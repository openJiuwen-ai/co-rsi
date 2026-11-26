# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Trusted YAML declarations and candidate resource boundaries."""

import pytest
import yaml

from corsi.agents.components import rules, validate_agent
from corsi.contracts.models import FileState, ScopeSpec
from corsi.run.evolution import compile_policy
from corsi.run.experiment import load_legacy_experiment as load_experiment
from corsi.substrate.storage.scope_guard import ScopeGuard
from tests.support.paths import PROJECT

EXPERIMENT = PROJECT / "tests/fixtures/evolution/resources.yaml"


def test_yaml_components_modules_freeze_and_permissions(tmp_path):
    resolved = load_experiment(EXPERIMENT)
    config = resolved["config"]
    assert "components_file" not in config["agent"]
    assert config["agent"]["components"]["tool"] == ["tools/**"]
    assert any(row["path"].endswith("components.yaml") for row in resolved["sources"])
    scope, operators = compile_policy(
        config,
        ["runtime/**", "tools/**", "agent.yaml", "components.yaml"],
        config["agent"]["components"],
    )
    guard = ScopeGuard(ScopeSpec(scope["editable"], scope["readonly"], scope["no_access"]))
    for path in (
        "runtime/agent.py",
        "tools/shell.py",
        "agent.yaml",
        "skills/main/SKILL.md",
    ):
        assert guard.resolve(path) == "editable"
    assert guard.resolve("components.yaml") == "no_access"
    assert guard.resolve("runtime/llm.py") == "hidden"  # Modules narrow the full code component.
    assert guard.resolve("tools/new.py") == "hidden"
    assert operators["filter"]["name"] == "ResourceGuard"
    frozen = tmp_path / "frozen.yaml"
    frozen.write_text(yaml.safe_dump(config))
    assert load_experiment(frozen)["sha256"] == resolved["sha256"]


@pytest.mark.parametrize(
    "value",
    [
        {"code": ["../outside"]},
        {"code": ["**"]},
        {"code": ["components.yaml"]},
        {"first": ["tools/**"], "second": ["tools/a.py"]},
        {"first": ["runtime/**"], "second": ["runtime/more/**"]},
        {"code": ["runtime/*.py"]},
        {"code": ["runtime/**", "runtime/**"]},
    ],
)
def test_invalid_declarations(value):
    with pytest.raises(ValueError):
        rules(value)


@pytest.mark.parametrize(
    "config",
    [
        {"llm": {"model": "other"}},
        {"max_turns": 100},
        {"timeout": 10000},
        {"tools": ["../secret"]},
        {"prompts": {"system": "skills/private.md"}},
        {"tools": ["shell", "shell"]},
        {"skills": None},
    ],
)
def test_trusted_controls_cannot_enter_agent_config(config):
    with pytest.raises(ValueError):
        validate_agent(yaml.safe_dump(config))


@pytest.mark.parametrize(
    "override",
    [
        {"agent": {"target": {"trusted_model_gateway": False}}},
        {"agent": {"target": {"model_api": "unknown"}}},
        {"evolution": {"modules": {"bad": ["components.yaml"]}}},
        {"evolution": {"modules": {"bad": ["tools/**"]}}},
    ],
)
def test_unsafe_execution_rejected_at_yaml_entry(tmp_path, override):
    config = tmp_path / "bad.yaml"
    config.write_text(yaml.safe_dump(dict(extends=str(EXPERIMENT), **override)))
    with pytest.raises(ValueError):
        load_experiment(config)


def test_yaml_component_file_can_narrow_registered_paths(tmp_path):
    declarations = tmp_path / "components.yaml"
    declarations.write_text("code: [rails/**, sub_agents/**]\nskill: [skills/**]\n")
    config = load_experiment(EXPERIMENT)["config"]
    config["agent"].pop("components")
    config["agent"]["components_file"] = "components.yaml"
    config["evolution"].update(
        editable_components=["code"], readonly_components=["skill"], modules={}
    )
    path = tmp_path / "experiment.yaml"
    path.write_text(yaml.safe_dump(config))
    value = load_experiment(path)["config"]
    scope, _ = compile_policy(value, ["components.yaml"], value["agent"]["components"])
    guard = ScopeGuard(ScopeSpec(scope["editable"], scope["readonly"], scope["no_access"]))
    assert guard.resolve("rails/new.py") == "editable"
    assert guard.resolve("sub_agents/new.md") == "editable"
    assert guard.resolve("skills/main/SKILL.md") == "readonly"
    assert guard.resolve("tools/shell.py") == "hidden"
    assert guard.resolve("runtime/agent.py") == "hidden"


def test_custom_component_name_cannot_bypass_external_metering():
    config = load_experiment(EXPERIMENT)["config"]
    config["agent"]["target"]["trusted_model_gateway"] = False
    config["evolution"].update(editable_components=["prompt"], readonly_components=[], modules={})
    with pytest.raises(ValueError, match="trusted_model_gateway"):
        compile_policy(config, [], {"prompt": ["rails/**"]})


def test_legacy_prompt_transfer_cannot_silently_drop_another_prompt(monkeypatch):
    import corsi.run.resource_transfer as transfer
    from corsi.run.experiment import _transfer_prompt

    root = {"prompts/system.md": FileState(b"system"), "prompts/alternate.md": FileState(b"original")}
    selected = dict(root, **{"prompts/alternate.md": FileState(b"evolved")})
    monkeypatch.setattr(transfer, "selected_resources", lambda *args: ({}, selected, root))
    with pytest.raises(ValueError, match="transfer_resources"):
        _transfer_prompt("unused")
