# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Migrated experiments prepare and resume without access to their input YAML graph."""

import json
import os
import shutil
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from corsi.adapters.benchmarks.registry import BENCHMARKS
from corsi.agents.registry import HARNESSES
from tests.support.experiment_fixture_builder import write_fixture
from corsi.run.experiment_run import execute
from tests.support.experiment_configs import entry
from tests.support.miniagent_http import provider
from tests.support.native_methods import LocalMethodBenchmark
from tests.support.resource_evolution import synthetic_source_plan


def test_prepare_and_resume_use_frozen_flat_config_without_original_yaml(tmp_path, monkeypatch):
    monkeypatch.setitem(
        HARNESSES,
        "miniagent",
        replace(HARNESSES["miniagent"], target="tests.support.native_methods:LocalMethodTarget"),
    )
    monkeypatch.setitem(
        BENCHMARKS, "searchqa", LocalMethodBenchmark(**vars(BENCHMARKS["searchqa"]))
    )
    synthetic_source_plan(monkeypatch)
    config = entry(method="gepa", dataset="sampled")
    config["overrides"] = {"benchmark": {"counts": {"train": 2, "val": 1, "test": 1}}}
    # An external checkout can be removed after prepare. Keep source checkout fixtures intact.
    for role in ("dataset", "method"):
        source = Path(config[role])
        fragment = tmp_path / (role + ".yaml")
        shutil.copyfile(source, fragment)
        config[role] = fragment.name
    selected = tmp_path / "selected.yaml"
    selected.write_text(yaml.safe_dump(config), encoding="utf-8")
    standalone = tmp_path / "experiment.yaml"
    write_fixture(selected, standalone)
    for path in (selected, tmp_path / "dataset.yaml", tmp_path / "method.yaml"):
        path.unlink()
    output = tmp_path / "prepared"
    prepared, code = execute(output, config=standalone, prepare_only=True, offline=True)
    assert code == 0 and prepared["model_calls"] == 0
    metadata = json.loads((output / "reports/experiment.json").read_text())
    assert metadata["experiment"]["schema_version"] == 3
    assert metadata["experiment"]["config"]["evolution"]["strategy"] == "gepa"
    assert yaml.safe_load((output / "reports/experiment.yaml").read_text())["schema_version"] == 3
    recipe = (output / "input/recipe.yaml").read_bytes()
    members = {
        split: (output / "input/dataset" / (split + ".jsonl")).read_bytes()
        for split in ("train", "val", "test")
    }
    standalone.unlink()
    restored, code = execute(output, resume=True, prepare_only=True, offline=True)
    assert code == 0 and restored["model_calls"] == 0
    assert (output / "input/recipe.yaml").read_bytes() == recipe
    assert json.loads((output / "reports/experiment.json").read_text()) == metadata
    assert all(
        (output / "input/dataset" / (split + ".jsonl")).read_bytes() == value
        for split, value in members.items()
    )
    assert not (output / "logs/run.log").exists()
    text = (output / "README.md").read_text()
    assert "GEPA" in text or "gepa" in text
    with pytest.raises(ValueError, match="requires corsi run"):
        execute(output, resume=True, evaluate_only=True)


def test_old_workspace_baseline_completes_and_resumes_without_replaying_test(tmp_path, monkeypatch):
    monkeypatch.setitem(
        HARNESSES,
        "miniagent",
        replace(HARNESSES["miniagent"], target="tests.support.native_methods:LocalMethodTarget"),
    )
    monkeypatch.setitem(
        BENCHMARKS, "searchqa", LocalMethodBenchmark(**vars(BENCHMARKS["searchqa"]))
    )
    synthetic_source_plan(monkeypatch)
    selected = tmp_path / "local_runs/.rsi_lab/configs/generated/baseline.yaml"
    selected.parent.mkdir(parents=True)
    config = entry(mode="baseline", dataset="sampled")
    for role, removed in (
        ("dataset", "experiments/harness-method-comparison/datasets/sampled/searchqa.yaml"),
        ("method", "experiments/harness-method-comparison/methods/component.yaml"),
    ):
        path = tmp_path / removed
        assert not path.exists()
        config[role] = os.path.relpath(path, selected.parent)
    config["overrides"] = {"benchmark": {"counts": {"train": 2, "val": 1, "test": 1}}}
    selected.write_text(yaml.safe_dump(config), encoding="utf-8")
    migrated = selected.with_name("single.yaml")
    write_fixture(selected, migrated)
    output = tmp_path / "old-result"

    def answer(response):
        response["choices"][0]["message"]["content"] = "42"
        return response

    with provider(transform=answer) as (model, requests):
        monkeypatch.setenv("OPENAI_API_KEY", model["api_key"])
        monkeypatch.setenv("OPENAI_BASE_URL", model["base_url"])
        monkeypatch.setenv("MODEL_NAME", model["model_name"])
        result, code = execute(output, config=migrated, evaluate_only=True, offline=True)
        assert code == 0 and result["final_complete"]
        assert result["metrics"]["correct"] == 1 and len(requests) == 1

        report = output / "reports/report.json"
        selected_version = json.loads(report.read_text())["selected_version"]
        migrated.unlink()
        resumed, code = execute(output, resume=True, evaluate_only=None, offline=True)
        assert code == 0 and resumed["final_complete"]
        assert resumed["metrics"] == result["metrics"] and len(requests) == 1
        assert json.loads(report.read_text())["selected_version"] == selected_version
        assert (output / "README.md").is_file()
