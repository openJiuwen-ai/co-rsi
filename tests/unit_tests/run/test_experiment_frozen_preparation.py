# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Migration and preparation can resume from the frozen experiment inputs."""

import json
import shutil
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from corsi.agents.registry import HARNESSES
from corsi.run.experiment_run import execute
from tests.support.synthetic_dataset import install_synthetic_dataset, set_offline_models
from tests.unit_tests.run.experiment_configurations import entry
from tests.unit_tests.run.experiment_fixture_materialization import write_fixture

pytestmark = pytest.mark.usefixtures("local_component_checks")


def test_prepare_and_resume_use_frozen_flat_config_without_original_yaml(tmp_path, monkeypatch):
    monkeypatch.setitem(
        HARNESSES,
        "liteagent",
        replace(HARNESSES["liteagent"], target="tests.unit_tests.agents.liteagent.local_execution:LocalMethodTarget"),
    )
    install_synthetic_dataset(monkeypatch, "searchqa")
    set_offline_models(monkeypatch)
    config = entry(method="gepa", dataset="sampled")
    config["overrides"] = {"benchmark": {"config": {"counts": {"train": 2, "val": 1, "test": 1}}}}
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
