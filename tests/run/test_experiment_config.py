# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Strict, source-tracked YAML composition independent of model credentials."""

import pytest

from corsi.run.experiment import ExperimentError, load_experiment, load_legacy_experiment
from tests.support.paths import PROJECT

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("case", ["valid", "other_prompt", "empty", "rejected_source"])
def test_prompt_transfer_reuses_validated_export_without_reopening_archive(
    tmp_path, monkeypatch, case
):
    from corsi.contracts.models import FileState
    from corsi.run import experiment, resource_transfer

    calls = []
    directory = tmp_path / "source-without-a-second-reader"

    def selected(source, requested):
        calls.append((source, requested))
        if case == "rejected_source":
            raise ValueError("Source validation rejected")
        root = {"prompts/system.md": FileState(b"initial"), "prompts/other.md": FileState(b"fixed")}
        files = dict(
            root, **{"prompts/system.md": FileState(b" \n" if case == "empty" else b"selected")}
        )
        if case == "other_prompt":
            files["prompts/other.md"] = FileState(b"changed")
        return dict(source_run_id="source-run", selected_version="selected-id"), files, root

    monkeypatch.setattr(resource_transfer, "selected_resources", selected)
    if case == "valid":
        provenance, prompt = experiment._transfer_prompt(directory)
        assert prompt == "selected"
        assert (
            provenance["source_run_id"] == "source-run"
            and provenance["selected_version"] == "selected-id"
        )
        assert provenance["source_run"] == str(directory)
        import hashlib

        assert provenance["prompt_sha256"] == hashlib.sha256(b"selected").hexdigest()
        assert provenance["scope"] == "prompts/system.md only; target runtime/tools remain fixed"
    elif case == "rejected_source":
        with pytest.raises(ValueError, match="Source validation rejected"):
            experiment._transfer_prompt(directory)
    else:
        with pytest.raises(
            ExperimentError,
            match="Legacy transfer" if case == "other_prompt" else "Source Prompt is empty",
        ):
            experiment._transfer_prompt(directory)
    assert calls == [(directory, ["prompt"])]


def test_builtin_profiles_compose_agent_benchmark_policy_and_budget():
    root = PROJECT / "tests/fixtures/legacy-config"
    smoke = load_legacy_experiment(root / "searchqa-smoke.yaml")
    pilot = load_legacy_experiment(root / "searchqa-pilot.yaml")
    assert smoke["config"]["benchmark"]["counts"] == dict(train=4, val=4, test=8)
    assert pilot["config"]["benchmark"]["counts"] == dict(train=40, val=40, test=100)
    assert smoke["sha256"] != pilot["sha256"]
    assert len(smoke["sources"]) == 3
    assert smoke["config"]["orchestrator"]["operators"]["rollout"]["config"]["sample_size"] == 8
    assert smoke["config"]["agent"]["target"]["model_env"] == "MODEL_NAME"
    aime = load_legacy_experiment(root / "aime.yaml")["config"]
    assert aime["benchmark"]["name"] == "aime" and aime["agent"]["target"]["max_tokens"] == 32768
    assert aime["orchestrator"]["operators"]["rollout"] == dict(use="full_or_random_sampler")


@pytest.mark.parametrize(
    "body",
    [
        "name: one\nname: two\n",
        "extends: self.yaml\n",
        "agent: {api_key: secret}\n",
        "loop: {budget: {tokens: 4}}\n",
        "benchmark: {scoring: unknown}\n",
        "agent: {target: {max_tokens: true}}\n",
        "typo_field: 4\n",
        "operators: {gate: {use: 7}}\n",
        "operators: {gate: {use: ''}}\n",
    ],
)
def test_invalid_yaml_is_rejected_before_data_or_models(tmp_path, body):
    path = tmp_path / "self.yaml"
    base = PROJECT / "tests/fixtures/legacy-config/searchqa-smoke.yaml"
    prefix = f"extends: {base.as_posix()}\n" if not body.startswith("extends") else ""
    path.write_text(prefix + body)
    with pytest.raises((ValueError, TypeError)):
        load_experiment(path)


def test_operator_selector_replaces_binding_while_config_only_merges(tmp_path):
    path = tmp_path / "custom.yaml"
    base = PROJECT / "tests/fixtures/legacy-config/searchqa-smoke.yaml"
    path.write_text(
        f"extends: {base.as_posix()}\norchestrator:\n  operators:\n    optimize: {{use: other_method}}\n    gate: {{config: {{maximum_token_ratio: 1.0}}}}\n"
    )
    config = load_legacy_experiment(path)["config"]
    assert config["orchestrator"]["operators"]["optimize"] == dict(use="other_method")
    assert config["orchestrator"]["operators"]["gate"]["name"] == "AgentGate"
    assert config["orchestrator"]["operators"]["gate"]["config"]["minimum_retention"] == 1


def test_source_hash_detects_semantically_equal_file_changes(tmp_path):
    p = tmp_path / "config.yaml"
    base = PROJECT / "tests/fixtures/legacy-config/searchqa-smoke.yaml"
    p.write_text(f"extends: {base.as_posix()}\n")
    before = load_legacy_experiment(p)
    p.write_text(p.read_text() + "# comment\n")
    after = load_legacy_experiment(p)
    assert before["sha256"] == after["sha256"]
    assert before["sources"] != after["sources"]


def test_standalone_configuration_requires_all_six_operator_bindings(tmp_path):
    import yaml

    config = load_legacy_experiment(PROJECT / "tests/fixtures/legacy-config/searchqa-smoke.yaml")[
        "config"
    ]
    config["schema_version"] = 3
    del config["orchestrator"]["operators"]["gate"]
    path = tmp_path / "missing-gate.yaml"
    path.write_text(yaml.safe_dump(config))
    with pytest.raises(ExperimentError, match=r"orchestrator.operators.gate: Required"):
        load_experiment(path)


@pytest.mark.parametrize(
    "concurrency",
    [
        dict(max_operator_calls=2, max_active_workers=3),
        dict(calls=2, executions=3),
    ],
)
def test_experiment_concurrency_reaches_compiled_recipe(tmp_path, concurrency):
    from corsi.run.experiment import plan_experiment
    from tests.support.experiment_configs import configuration, write_single_config

    config = tmp_path / "concurrency.yaml"
    value = configuration(benchmark="aime", mode="baseline", dataset="sampled")
    value["loop"]["concurrency"] = concurrency
    write_single_config(config, value)
    plan = plan_experiment(config, tmp_path / "output")
    assert plan["recipe"]["loop"]["concurrency"] == dict(max_operator_calls=2, max_active_workers=3)


@pytest.mark.parametrize(
    "value",
    [
        dict(max_active_workers=0),
        dict(max_operator_calls=True),
        dict(calls=2, max_operator_calls=3),
        dict(typo=2),
    ],
)
def test_experiment_rejects_invalid_concurrency(tmp_path, value):
    import yaml

    from tests.support.experiment_configs import write_config

    config = write_config(
        tmp_path / "invalid.yaml", benchmark="aime", mode="baseline", dataset="sampled"
    )
    document = yaml.safe_load(config.read_text())
    document["loop"]["concurrency"] = value
    config.write_text(yaml.safe_dump(document))
    with pytest.raises(ValueError):
        load_experiment(config)
