# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Resource scope and the public snapshot bridge at the subprocess boundary."""

import sys

import pytest
import yaml

from corsi.agents.components import backend_rules, component_for
from corsi.agents.registry import harness
from corsi.contracts.models import ScopeSpec
from corsi.run.experiment import ExperimentError, load_legacy_experiment, plan_experiment
from corsi.run.harness import _recipe
from corsi.substrate.storage.scope_guard import ScopeGuard
from tests.support.paths import PROJECT


def test_experiment_uses_selected_manifest_and_independent_worker(tmp_path):
    path = tmp_path / "experiment.yaml"
    value = dict(
        extends=str(PROJECT / "tests/fixtures/legacy-config/searchqa-pilot.yaml"),
        agent=dict(
            backend="jiuwenswarm",
            resources="resources",
            environment="runtime",
            target=dict(prompt_profile="qa_skill_v1"),
            components={"skill": ["skills/*/SKILL.md"], "prompt": ["prompts/system.md"]},
            worker=dict(backend="miniagent", max_turns=1),
        ),
        evolution=dict(
            strategy="bounded_patch", editable_components=["skill"], readonly_components=["prompt"]
        ),
    )
    path.write_text(yaml.safe_dump(value))
    config = load_legacy_experiment(path)["config"]
    agent = config["agent"]
    profile = dict(
        config,
        target=agent["target"],
        worker=agent["worker"],
        resources=agent["resources"],
        components=agent["components"],
    )
    selected = harness("jiuwenswarm")
    native = dict(source_dir=str(tmp_path), python_executable=sys.executable)
    recipe = _recipe("jiuwenswarm", selected, native, profile, {})
    assert recipe["target"]["adapter"]["name"] == "AgentTarget"
    assert recipe["worker"]["client"]["config"]["backend"] == "miniagent"
    assert "source_dir" not in recipe["worker"]["client"]["config"]

    def scope(recipe):
        spec = recipe["scope"]
        return ScopeGuard(ScopeSpec(spec["editable"], spec["readonly"], spec["no_access"]))

    assert scope(recipe).resolve("skills/strict_output/SKILL.md") == "editable"
    assert scope(recipe).resolve("skills/strict_output/run.py") == "hidden"
    assert scope(recipe).resolve("skills/nested/strict_output/SKILL.md") == "hidden"
    assert scope(recipe).resolve("prompts/system.md") == "readonly"
    value["agent"]["components"] = {"prompt": ["agent.yaml"], "skill": ["skills/*/SKILL.md"]}
    path.write_text(yaml.safe_dump(value))
    with pytest.raises(ValueError, match=r"agent.yaml"):
        load_legacy_experiment(path)
    value["agent"]["components"] = {"skill": ["skills/*/SKILL.md"], "prompt": ["prompts/system.md"]}
    value["evolution"]["modules"] = {"one": ["skills/strict_output/SKILL.md"]}
    path.write_text(yaml.safe_dump(value))
    config = load_legacy_experiment(path)["config"]
    profile["evolution"] = config["evolution"]
    narrowed = scope(_recipe("jiuwenswarm", selected, native, profile, {}))
    assert narrowed.resolve("skills/strict_output/SKILL.md") == "editable"
    assert narrowed.resolve("skills/another/SKILL.md") == "hidden"
    assert component_for("skills/another/SKILL.md", backend_rules(selected)) == "skill"


@pytest.mark.parametrize(
    ("category", "resource", "accepted"),
    [
        ("skill", "skills/strict_output/SKILL.md", True),
        ("skill", "prompts/system.md", False),
        ("prompt", "skills/strict_output/SKILL.md", False),
        ("custom", "skills/strict_output/SKILL.md", False),
    ],
)
def test_experiment_plan_checks_paths_within_registered_category(
    tmp_path, monkeypatch, category, resource, accepted
):
    from corsi.agents.jiuwenswarm import environment

    monkeypatch.setattr(
        environment,
        "load_environment",
        lambda _: {
            "backend": "jiuwenswarm",
            "source_dir": str(tmp_path),
            "python_executable": sys.executable,
        },
    )
    config = tmp_path / "experiment.yaml"
    from corsi.run.experiment import _merge

    template = yaml.safe_load(
        (
            PROJECT
            / "experiments/harness-method-comparison/jiuwenswarm-searchqa-component-prompt.yaml"
        ).read_text()
    )
    value = _merge(
        template,
        dict(
            agent=dict(
                resources="resources",
                target=dict(prompt_profile="qa_skill_v1", allowed_tools=["read_file"]),
                components={category: [resource]},
            ),
            evolution=dict(editable_components=[category], readonly_components=[], modules={}),
        ),
    )
    config.write_text(yaml.safe_dump(value))
    destination = tmp_path / "prepared"
    if accepted:
        plan = plan_experiment(config, destination)
        assert plan["recipe"]["scope"]["editable"] == [resource]
    else:
        with pytest.raises(ExperimentError, match=f"Resource {category}: {resource}"):
            plan_experiment(config, destination)
    assert not destination.exists()
