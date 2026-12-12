# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json
import subprocess
import sys

import pytest
import yaml

from corsi.kernel.recipe import RecipeError, load_recipe
from corsi.run.experiment import ExperimentError, load_experiment
from tests.support.paths import PROJECT


def test_experiment_yaml_size_limit_in_bytes(tmp_path):
    source = PROJECT / "examples/searchqa_harness/variants/liteagent-sampled/liteagent-searchqa-ace.yaml"
    prefix = source.read_bytes() + "\n# 注释".encode()
    content = prefix.ljust(256 * 1024, b" ")
    path = tmp_path / "experiment.yaml"
    path.write_bytes(content)
    assert load_experiment(path)["config"]["schema_version"] == 3
    path.write_bytes(content + b" ")
    with pytest.raises(ExperimentError, match="256 KiB"):
        load_experiment(path)


@pytest.mark.parametrize("field", ["evolution.search"])
def test_formal_loader_names_legacy_fields_before_reading_them(tmp_path, field):
    document = {"schema_version": 3}
    if "." in field:
        owner, key = field.split(".")
        document[owner] = {key: "missing.yaml"}
        if owner == "evolution":
            document[owner]["strategy"] = "gepa"
    else:
        document[field] = "missing.yaml"
    with pytest.raises(ExperimentError, match=field.replace(".", r"\.") + ".*expected fields"):
        load_experiment(tmp_path / "new.yaml", content=yaml.safe_dump(document).encode())


def test_lab_cli_and_recipe_share_anchor_semantics(tmp_path, recipe_config, monkeypatch):
    import importlib.util

    tool = PROJECT / "plugins/rsi-lab/tools/rsi_lab_core.py"
    spec = importlib.util.spec_from_file_location("lab_single_experiment", tool)
    lab = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lab)
    monkeypatch.setattr(lab, "_framework_python", lambda _root: sys.executable)

    raw = (
        PROJECT / "examples/searchqa_harness/variants/liteagent-sampled/liteagent-searchqa-ace.yaml"
    ).read_text()
    config = yaml.safe_load(raw)
    flow = config["orchestrator"]
    raw = raw.replace("  stage_timeout: 7200", "  stage_timeout: &timeout 7200", 1)
    raw = raw.replace("  execution_timeout: 420", "  execution_timeout: *timeout", 1)
    raw = raw.replace("  target:\n", "  target:\n    <<: &options {upstream_stream: false}\n", 1)
    raw = raw.replace("  worker:\n", "  worker:\n    <<: [*options, {max_turns: 15}]\n", 1)
    path = tmp_path / "experiment.yaml"
    path.write_text(raw)
    cli = json.loads(
        subprocess.check_output(
            [
                sys.executable,
                "-m",
                "corsi",
                "agent",
                "plan",
                "--config",
                str(path),
                "--format",
                "json",
            ],
            text=True,
        )
    )
    lab_preview = lab._check_yaml_schema(PROJECT, path, content=raw, details=True)
    assert lab_preview["surface"] == cli["effective"]["scope"]
    selected = cli["effective"]["operators"]["optimize"]
    assert selected["name"] == "ACEPlaybookUpdater"
    assert lab_preview["effective"]["operators"]["optimize"] == selected["module"] + "." + selected["name"]
    assert cli["config"]["agent"]["worker"]["max_turns"] == 1
    assert cli["config"]["evaluation"]["execution_timeout"] == cli["config"]["loop"]["stage_timeout"]
    assert cli["config"]["orchestrator"] == flow

    recipe_path = tmp_path / "recipe.yaml"
    recipe = yaml.safe_dump(recipe_config)
    recipe = recipe.replace("loop:\n", "loop:\n  <<: {max_attempts: 12}\n", 1)
    recipe_path.write_text(recipe)
    assert (
        load_recipe(recipe_path, components=False).config["loop"]["max_attempts"]
        == recipe_config["loop"]["max_attempts"]
    )
    for invalid in (
        raw.replace("  worker:\n", "  worker:\n    max_turns: 2\n", 1),
        raw.replace("{max_turns: 15}", "{max_turns: 15, max_turns: 10}"),
    ):
        with pytest.raises(ExperimentError, match="unique strings"):
            load_experiment(path, content=invalid.encode())
        with pytest.raises(lab.LabError, match="unique strings"):
            lab._check_yaml_schema(PROJECT, path, content=invalid)
    recipe_path.write_text(recipe.replace("<<: {max_attempts: 12}", "<<: {max_attempts: 12, max_attempts: 3}"))
    with pytest.raises(RecipeError):
        load_recipe(recipe_path, components=False)
