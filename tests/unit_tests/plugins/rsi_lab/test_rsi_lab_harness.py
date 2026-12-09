# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Keep the selected Harness template independent of the mutation CLI."""

import importlib.util
import shutil

import yaml

from tests.support.paths import PROJECT


def test_harness_template_drives_the_preview_and_run(tmp_path, monkeypatch):
    project = PROJECT
    tool = project / "plugins/rsi-lab/tools/rsi_lab_core.py"
    spec = importlib.util.spec_from_file_location("rsi_lab_harness_test", tool)
    core = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)
    for folder in ("src", "library", "adapters", "config"):
        shutil.copytree(
            project / folder,
            tmp_path / folder,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
    monkeypatch.setattr(core, "list_operators", lambda _: [{"name": "agentic_mutator"}])
    monkeypatch.setattr(core, "_image_python", lambda _: "/opt/corsi-env/bin/python")

    base = "examples/searchqa_harness/variants/jiuwenswarm-sampled/jiuwenswarm-searchqa-component-prompt.yaml"
    template = tmp_path / base
    template.parent.mkdir(parents=True)
    shutil.copyfile(project / base, template)
    catalog = {entry["path"]: entry for entry in core.list_experiments(tmp_path)}
    assert catalog[base]["backend"] == "jiuwenswarm"
    assert catalog[base]["scope"]["rules"][0]["path"] == "prompts/system.md"
    assert catalog[base]["method_availability"]["gepa"]["available"]

    form = dict(base=base, name="try-jiuwen", max_attempts=1, training_mode="attempts", agent_backend="codex")
    preview = core.create_experiment(tmp_path, {**form, "action": "preview-yaml"})
    config = yaml.safe_load(preview["content"])
    assert config["agent"]["backend"] == "jiuwenswarm"
    assert config["agent"]["environment"] == "/opt/corsi-backends/jiuwenswarm"
    draft = tmp_path / "expanded.yaml"
    draft.write_text(preview["content"], encoding="utf-8")
    assert core._check_yaml_schema(tmp_path, draft, content=draft.read_text())["editable"] == ["prompts/system.md"]

    saved = core.create_experiment(tmp_path, form)
    planned = core.start_run(tmp_path, {"run_name": "try-jiuwen", "experiment": saved["path"]})
    assert planned["image"] == catalog[base]["runtime_image"]
    prepare = next(command for command in planned["commands"] if command["step"] == "prepare")
    assert f"/opt/corsi/{saved['path']}" in prepare["argv"]
    method_form = dict(
        base=base,
        name="try-jiuwen-gepa",
        method="gepa",
        max_attempts=1,
        training_mode="attempts",
        action="preview-yaml",
    )
    prompt_preview = yaml.safe_load(core.create_experiment(tmp_path, method_form)["content"])
    assert prompt_preview["agent"]["backend"] == "jiuwenswarm"
    assert prompt_preview["evolution"]["strategy"] == "gepa"
    assert prompt_preview["orchestrator"]["config"]["max_iterations"] == 1
    draft.write_text(yaml.safe_dump(prompt_preview), encoding="utf-8")
    assert core._check_yaml_schema(tmp_path, draft, content=draft.read_text())["editable"] == ["prompts/system.md"]
