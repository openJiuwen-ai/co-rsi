# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Experiment selection, composition, and configurable stage boundaries."""

from functools import partial

import pytest

from corsi.run.experiment import load_legacy_experiment as load_experiment
from tests.unit_tests.run.experiment_configurations import write_config as _write_config

write_config = partial(_write_config, legacy=True)


@pytest.mark.parametrize(
    "override",
    [
        dict(training=dict(num_epochs=1, batch_size=8)),
        dict(evolution=dict(editable_components=["code"])),
    ],
)
def test_conflicting_schedule_unknown_parameters_and_resource_scope_rejected(tmp_path, override):
    config = tmp_path / "invalid.yaml"
    with pytest.raises(ValueError):
        write_config(config, method="gepa", overrides=override)
        load_experiment(config)


@pytest.mark.parametrize("method,stage,schema", [("ahe", "gate", 1)])
def test_experiment_rejects_explicit_unused_or_fixed_stage(tmp_path, method, stage, schema):
    import yaml

    from tests.unit_tests.run.experiment_configurations import entry

    path = tmp_path / "method.yaml"
    patch = {"orchestrator": {"operators": {stage: {"use": "simple_hillclimb_gate"}}}}
    if schema == 1:
        write_config(path, method=method, overrides=patch)
    else:
        path.write_text(yaml.safe_dump(dict(entry(method=method), overrides=patch)))
    with pytest.raises(ValueError, match=rf"orchestrator.operators.{stage}"):
        load_experiment(path)


def test_native_method_discards_inherited_default_stages_but_checks_local_ones(tmp_path):
    import yaml

    base = write_config(tmp_path / "base.yaml", method="component")
    native = write_config(tmp_path / "native.yaml", method="ace")
    policy = yaml.safe_load(native.read_text())["evolution"]
    patch = {"extends": base.name, "training": None, "evolution": policy}
    native.write_text(yaml.safe_dump(patch))
    assert set(load_experiment(native)["config"]["orchestrator"]["operators"]) == {
        "rollout",
        "diagnose",
        "optimize",
        "filter",
    }
    patch["orchestrator"] = {"operators": {"select": {"use": "greedy_best"}}}
    native.write_text(yaml.safe_dump(patch))
    with pytest.raises(ValueError, match="orchestrator.operators.select"):
        load_experiment(native)


def test_jiuwen_and_current_liteagent_method_assembly_coexist(tmp_path, monkeypatch):
    from corsi.run.experiment import plan_experiment

    metadata = dict(
        backend="jiuwenswarm",
        source_dir=str(tmp_path / "native/sources/jiuwenswarm"),
        python_executable=str(tmp_path / "native/venv/bin/python"),
    )
    monkeypatch.setattr("corsi.agents.jiuwenswarm.environment.load_environment", lambda directory: metadata)
    for method, benchmark, flow in (
        ("component", "hotpotqa", "default"),
        ("opro", "searchqa", "opro"),
        ("ahe", "searchqa", "ahe"),
    ):
        jiuwen = plan_experiment(
            _write_config(
                tmp_path / ("jiuwen-" + method + ".yaml"),
                method=method,
                benchmark=benchmark,
                harness="jiuwenswarm",
                dataset="sampled",
            ),
            tmp_path / ("jiuwen-" + method),
        )["recipe"]
        assert jiuwen["orchestrator"]["use"] == flow
        target, worker = jiuwen["target"]["adapter"], jiuwen["worker"]["client"]
        assert target["name"] == "LocalTarget" and target["config"]["backend"] == "jiuwenswarm"
        assert (worker["module"], worker["name"]) == (
            "corsi.adapters.workers.client",
            "AgentClient",
        )
        if method == "component":
            assert jiuwen["scope"] == dict(
                editable=["agent.yaml", "prompts/system.md", "skills/strict_output/SKILL.md"],
                readonly=[],
                no_access=["config/**", "components.yaml"],
            )

    image = "liteagent-test:explicit"
    for method, flow in (("component", "default"), ("ace", "ace"), ("opro", "opro"), ("ahe", "ahe")):
        mini = plan_experiment(
            _write_config(
                tmp_path / ("mini-" + method + ".yaml"),
                method=method,
                overrides=dict(agent=dict(target=dict(container_image=image), worker=dict(container_image=image))),
            ),
            tmp_path / ("mini-" + method),
        )["recipe"]
        assert mini["orchestrator"]["use"] == flow
        assert mini["target"]["adapter"]["config"]["container_image"] == image
        assert mini["worker"]["client"]["config"]["container_image"] == image
        assert mini["target"]["adapter"]["config"]["backend"] == "liteagent"
        assert mini["worker"]["client"]["config"]["backend"] == "liteagent"
