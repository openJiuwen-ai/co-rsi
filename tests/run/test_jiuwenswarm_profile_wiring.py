# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Frozen C profile identity is enforced across public Target boundaries."""

import sys
from copy import deepcopy
from pathlib import Path

import pytest
import yaml

from corsi.adapters.shared.native_options import native_options, normalize_native
from corsi.adapters.workers.client import AgentClient
from corsi.agents.jiuwenswarm.runner import prompt_profile_identity

pytestmark = pytest.mark.unit


def target_config(tmp_path):
    return normalize_native(
        dict(
            backend="jiuwenswarm",
            source_dir=str(tmp_path),
            python_executable=sys.executable,
            prompt_profile="qa_text_v1",
            max_tokens=16384,
        ),
        tmp_path,
    )


def test_profile_identity_is_frozen_and_rechecked_before_adapter_execution(tmp_path):
    frozen = target_config(tmp_path)
    assert frozen["prompt_profile_identity"] == prompt_profile_identity("qa_text_v1")
    assert normalize_native(frozen, tmp_path) == frozen
    assert native_options(frozen)["allowed_tools"] == ()
    changed = deepcopy(frozen)
    changed["prompt_profile_identity"]["runtime_files"]["profile.py"] = "0" * 64
    with pytest.raises(ValueError, match="identity changed"):
        normalize_native(changed, tmp_path)
    with pytest.raises(ValueError, match="identity changed"):
        native_options(changed)


@pytest.mark.parametrize(
    "field,value",
    [("prompt_profile", "qa_text_v1"), ("prompt_profile_identity", {"profile": "qa_text_v1"})],
)
def test_target_profile_never_becomes_a_worker_option(tmp_path, field, value):
    with pytest.raises(ValueError, match="Worker option|trusted native profile"):
        AgentClient.normalize_config(
            dict(backend="jiuwenswarm", **{field: value}), base_dir=tmp_path
        )


@pytest.mark.parametrize("benchmark", ("aime", "searchqa", "hotpotqa", "nq", "triviaqa", "musique"))
def test_public_experiment_freezes_profile_before_recipe_preparation(
    tmp_path, monkeypatch, benchmark
):
    from corsi.run.experiment import load_experiment, plan_experiment
    from corsi.run.experiment_composition import verify_frozen
    from tests.support.experiment_configs import entry

    path = tmp_path / "public.yaml"
    path.write_text(
        yaml.safe_dump(
            entry(benchmark=benchmark, harness="jiuwenswarm", mode="baseline", dataset="sampled")
        ),
        encoding="utf-8",
    )
    from tests.support.experiment_configs import write_single_config

    write_single_config(path, yaml.safe_load(path.read_text()))
    resolved = load_experiment(path)
    expected = prompt_profile_identity("qa_skill_v1")
    assert resolved["config"]["agent"]["target"]["prompt_profile_identity"] == expected
    verify_frozen(resolved, resolved["config"])
    monkeypatch.setattr(
        "corsi.agents.jiuwenswarm.environment.load_environment",
        lambda _: dict(
            backend="jiuwenswarm", source_dir=str(tmp_path), python_executable=sys.executable
        ),
    )
    plan = plan_experiment(path, tmp_path / "prepared")
    assert plan["profile"]["target"]["prompt_profile_identity"] == expected
    assert plan["recipe"]["target"]["adapter"]["config"]["prompt_profile_identity"] == expected
    assert not (tmp_path / "prepared").exists()

    # A persisted execution configuration must reject later trusted-code drift.
    frozen = tmp_path / "frozen.yaml"
    frozen.write_text(yaml.safe_dump(resolved["config"]), encoding="utf-8")
    changed = deepcopy(expected)
    changed["runtime_files"]["profile.py"] = "0" * 64
    monkeypatch.setattr(
        "corsi.agents.jiuwenswarm.runner.prompt_profile_identity", lambda _: changed
    )
    with pytest.raises(ValueError, match="identity changed"):
        load_experiment(frozen)


@pytest.mark.usefixtures("local_component_checks")
def test_resume_rejects_drift_in_frozen_profile_resource_bytes(tmp_path, monkeypatch):
    from corsi.agents.jiuwenswarm.runtime import profile
    from corsi.kernel.recipe import RecipeError
    from corsi.run import experiment_run
    from corsi.run.experiment import load_experiment
    from tests.support.experiment_configs import write_config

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
    resolved = load_experiment(config)
    run = experiment_run._initialize(tmp_path / "experiment", config, plan={"resolved": resolved})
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

    with pytest.raises(RecipeError, match=r"target\.adapter\.config: Component check failed"):
        experiment_run.execute(run, resume=True, prepare_only=True, offline=True)
    assert report.read_bytes() == frozen
    assert not (run / "logs").exists()
