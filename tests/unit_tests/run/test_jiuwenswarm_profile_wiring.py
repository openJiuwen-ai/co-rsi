# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Frozen C profile identity is enforced across public Target boundaries."""

import sys
from copy import deepcopy
from pathlib import Path

import pytest
import yaml

from corsi.agents.jiuwenswarm.runner import prompt_profile_identity

pytestmark = pytest.mark.unit


def test_public_experiment_freezes_profile_before_recipe_preparation(tmp_path, monkeypatch):
    from corsi.run.experiment import load_experiment, plan_experiment
    from corsi.run.experiment_composition import verify_frozen
    from tests.unit_tests.run.experiment_configurations import entry

    path = tmp_path / "public.yaml"
    path.write_text(
        yaml.safe_dump(entry(benchmark="searchqa", harness="jiuwenswarm", mode="baseline", dataset="sampled")),
        encoding="utf-8",
    )
    from tests.unit_tests.run.experiment_configurations import write_single_config

    write_single_config(path, yaml.safe_load(path.read_text()))
    resolved = load_experiment(path)
    expected = prompt_profile_identity("qa_skill_v1")
    assert resolved["config"]["agent"]["target"]["prompt_profile_identity"] == expected
    verify_frozen(resolved, resolved["config"])
    monkeypatch.setattr(
        "corsi.agents.jiuwenswarm.environment.load_environment",
        lambda _: dict(backend="jiuwenswarm", source_dir=str(tmp_path), python_executable=sys.executable),
    )
    plan = plan_experiment(path, tmp_path / "prepared")
    assert plan["profile"]["target"]["prompt_profile_identity"] == expected
    assert plan["recipe"]["target"]["adapter"]["config"]["prompt_profile_identity"] == expected
    assert not (tmp_path / "prepared").exists()

    # A persisted execution configuration must reject later trusted-code drift.
    frozen = tmp_path / "frozen.yaml"
    frozen.write_text(yaml.safe_dump(resolved["config"]), encoding="utf-8")
    changed = deepcopy(expected)
    changed["profile_version"] = "unknown"
    monkeypatch.setattr("corsi.agents.jiuwenswarm.runner.prompt_profile_identity", lambda _: changed)
    with pytest.raises(ValueError, match="identity changed"):
        load_experiment(frozen)


@pytest.mark.usefixtures("local_component_checks")
def test_resume_accepts_formatting_but_rejects_profile_version_change(tmp_path, monkeypatch):
    from corsi.agents.jiuwenswarm.runtime import profile
    from corsi.kernel.recipe import RecipeError
    from corsi.run import experiment_run
    from corsi.run.experiment import plan_experiment
    from tests.unit_tests.run.experiment_configurations import write_config

    config = write_config(
        tmp_path / "public.yaml",
        benchmark="aime",
        harness="jiuwenswarm",
        mode="baseline",
        dataset="sampled",
    )
    monkeypatch.setattr(
        "corsi.run.experiment.load_managed_environment",
        lambda *args: dict(source_dir=str(tmp_path), python_executable=sys.executable),
    )
    root = tmp_path / "experiment"
    plan = plan_experiment(config, root / "input")
    run = experiment_run._initialize(root, config, plan=plan)
    report = run / "reports/experiment.yaml"
    frozen = report.read_bytes()

    class PreparationReached(Exception):
        pass

    def stop_before_preparation(*args, **kwargs):
        raise PreparationReached

    monkeypatch.setattr("corsi.doctor.environment_checks", stop_before_preparation)
    with pytest.raises(PreparationReached):
        experiment_run.execute(run, resume=True, prepare_only=True, offline=True)

    bundled = Path(profile.__file__).parent
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    for name in profile.profile_file_names("qa_skill_v1"):
        (runtime / name).write_bytes((bundled / name).read_bytes())
    guard = runtime / "prompt_guard.py"
    guard.write_bytes(guard.read_bytes() + b"\n")
    monkeypatch.setattr(profile, "__file__", str(runtime / "profile.py"))

    with pytest.raises(PreparationReached):
        experiment_run.execute(run, resume=True, prepare_only=True, offline=True)

    monkeypatch.setattr(profile, "PROFILE_VERSION", "unknown")
    with pytest.raises(RecipeError, match=r"target\.adapter\.config: Component check failed"):
        experiment_run.execute(run, resume=True, prepare_only=True, offline=True)
    assert report.read_bytes() == frozen
    assert not (run / "logs").exists()
