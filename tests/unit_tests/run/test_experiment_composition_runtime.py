# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Frozen selection, CLI action and source method proof boundaries."""

import hashlib
import json

import pytest
import yaml

from corsi.run import experiment_run
from corsi.run.resource_transfer import source_method
from tests.unit_tests.run.experiment_configurations import write_config


def managed(root, resolved):
    (root / "reports").mkdir(parents=True)
    (root / "reports/experiment.yaml").write_text(
        yaml.safe_dump(resolved["config"]), encoding="utf8"
    )
    (root / "reports/experiment.json").write_text(
        json.dumps(dict(schema_version=1, layout="corsi.experiment.v1", experiment=resolved)),
        encoding="utf8",
    )


def frozen(config):
    payload = json.dumps(config, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    return dict(schema_version=3, config=config, sha256=hashlib.sha256(payload).hexdigest(),
        sources=[])


@pytest.mark.parametrize("location", ["metadata", "yaml"])
def test_frozen_v3_rejects_tampering_before_resume(tmp_path, location):
    authored = write_config(tmp_path / "experiment.yaml", mode="baseline")
    config = yaml.safe_load(authored.read_text())
    resolved = frozen(config)
    if location == "metadata":
        resolved["config"] = dict(config, name="changed")
    managed(tmp_path, resolved)
    if location == "metadata":
        (tmp_path / "reports/experiment.yaml").write_text(yaml.safe_dump(config))
    else:
        (tmp_path / "reports/experiment.yaml").write_text(
            yaml.safe_dump(dict(config, name="changed"))
        )
    reports = {path: path.read_bytes() for path in (tmp_path / "reports").iterdir()}
    with pytest.raises(ValueError, match="Frozen"):
        experiment_run.execute(tmp_path, resume=True, prepare_only=True, offline=True)
    assert {path: path.read_bytes() for path in reports} == reports
    assert not (tmp_path / "logs").exists()
    assert not (tmp_path / "input").exists()


@pytest.mark.parametrize("mode", ["baseline", "transfer"])
def test_v3_action_conflict_is_rejected_before_output_creation(tmp_path, mode):
    authored = write_config(tmp_path / "experiment.yaml", mode="baseline")
    config = yaml.safe_load(authored.read_text())
    config["mode"] = mode
    if mode == "transfer":
        source = tmp_path / "source"
        source.mkdir()
        config.update(transfer_from=str(source), transfer_resources=["prompt"])
    authored.write_text(yaml.safe_dump(config))
    output = tmp_path / "not-created"
    with pytest.raises(ValueError, match="requires corsi evaluate"):
        experiment_run.execute(output, config=authored, offline=True, evaluate_only=False)
    assert not output.exists()


def recipe(method, *, loop=True):
    use = dict(
        gepa="population",
        ace="ace",
        opro="benchmark_opro",
        ahe="benchmark_ahe",
        component="default",
    )[method]
    if method == "component":
        mutate = dict(
            module="corsi.adapters.operators.component_evolution",
            name="ComponentOptimize",
            config=dict(policy=dict(strategy="component_rca")),
        )
    else:
        mutate = dict(
            module="corsi.adapters.operators.native_methods",
            name="LiteAgentHarnessOptimize" if method == "ahe" else "MethodOptimize",
            config={} if method == "ahe" else dict(method=method),
        )
    return dict(
        orchestrator=dict(use=use, operators=dict(optimize=mutate)),
        loop=dict(max_attempts=1 if loop else 0),
    )


def source_metadata(root, method):
    config = dict(
        schema_version=3,
        mode="evolution",
        evolution=dict(strategy="component_rca" if method == "component" else method),
        loop=dict(max_attempts=1),
    )
    managed(root, frozen(config))
    return root / "run"


@pytest.mark.parametrize("method", ["gepa", "ace", "opro", "ahe", "component"])
def test_source_method_cross_checks_frozen_strategy_and_archived_wiring(tmp_path, method):
    run = source_metadata(tmp_path / "arbitrary-name", method)
    assert source_method(run, recipe(method), expected=method) == method


def test_transfer_method_cannot_be_inferred_from_directory_or_requested_name(tmp_path):
    run = source_metadata(tmp_path / "ace", "opro")
    with pytest.raises(ValueError, match="differs from the selected method"):
        source_method(run, recipe("opro"), expected="ace")
    with pytest.raises(ValueError, match="disagree"):
        source_method(run, recipe("ace"), expected="ace")


def test_recipe_only_source_needs_unambiguous_algorithm_wiring(tmp_path):
    assert source_method(tmp_path / "run", recipe("opro"), expected="opro") == "opro"
    ambiguous = dict(orchestrator=dict(use="batch", operators={}), loop=dict(max_attempts=2))
    with pytest.raises(ValueError, match="ambiguous"):
        source_method(tmp_path / "run", ambiguous, expected="opro")
    with pytest.raises(ValueError, match="no evolution attempts"):
        source_method(tmp_path / "run", recipe("opro", loop=False), expected="opro")
