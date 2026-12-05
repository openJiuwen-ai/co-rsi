# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Check sampled JiuwenSwarm baseline protocols and materialized study inputs."""

import json

import pytest
import yaml

from corsi.adapters.benchmarks.binding import resolve_reference
from corsi.agents.components import rules
from corsi.agents.registry import harness
from corsi.run.experiment import load_experiment, plan_experiment
from corsi.run.harness import prepare_profile
from tests.unit_tests.run.experiment_configurations import entry, write_config, write_single_config
from tests.support.benchmark_sources import searchqa_source as searchqa_source_fixture

__all__ = ["searchqa_source_fixture"]

DECLARATIONS = {"prompt": ["prompts/**"], "skill": ["skills/**"], "config": ["agent.yaml"]}


@pytest.mark.parametrize("name", ("aime", "searchqa"))
def test_baseline_keeps_the_approved_benchmark_protocol_and_explicit_transport(name, tmp_path):
    path = tmp_path / "baseline.yaml"
    path.write_text(
        yaml.safe_dump(
            entry(benchmark=name, mode="baseline", harness="jiuwenswarm", dataset="sampled")
        ),
        encoding="utf-8",
    )
    write_single_config(path, yaml.safe_load(path.read_text()))
    result = load_experiment(path)
    config = result["config"]
    # D-20261117-1055 fixes the ed983db protocols. The parallel LiteAgent
    # alignment may intentionally select a different release and sample plan.
    counts = (
        dict(train=30, val=10, test=20)
        if name == "aime"
        else (dict(train=16, val=10, test=32) if name == "nq" else dict(train=32, val=16, test=32))
    )
    expected = dict(use=name, config=dict(counts=counts, seed=42))
    if name == "aime":
        expected["config"]["prompt_protocol"] = "flashrsi-v1"
    elif name == "searchqa":
        expected["variant"] = "skillopt-hard-f1"
        expected["config"]["source"] = "skillopt2000"
    assert config["benchmark"] == expected
    assert config["loop"]["max_attempts"] == 0 and config["training"] is None
    assert config["orchestrator"] == dict(use="evaluation", config={}, operators={})
    agent = config["agent"]
    assert agent["backend"] == "jiuwenswarm" and agent["resources"] == "resources"
    assert agent["target"]["prompt_profile"] == "qa_skill_v1"
    assert agent["components"] == DECLARATIONS
    assert config["evolution"]["strategy"] == "component_rca"
    assert [row["path"] for row in result["sources"]] == [str(path)]
    target, worker = agent["target"], agent["worker"]
    assert target["model_api"] == worker["model_api"] == "auto"
    assert target["model_env"] == "MODEL_NAME" and worker["model_env"] == "WORKER_MODEL_NAME"
    assert target["max_calls"] == 11 and worker["max_calls"] == 4
    assert (
        target["trusted_model_gateway"]
        and target["model_only_network"]
        and target["upstream_stream"]
    )
    assert target["container_image"] == "corsi-jiuwenswarm:latest"
    assert worker["upstream_stream"]
    assert (
        not {"container_image", "trusted_model_gateway", "model_only_network", "enable_file_tools"}
        & worker.keys()
    )


def _prepare(name, raw, data, tmp_path, monkeypatch):
    config_path = tmp_path / "baseline.yaml"
    write_config(
        config_path,
        benchmark=name,
        mode="baseline",
        harness="jiuwenswarm",
        dataset="sampled",
        overrides=dict(benchmark=dict(config=dict(counts=dict(train=1, val=1, test=1)))),
    )
    config = load_experiment(config_path)["config"]
    native = dict(
        backend="jiuwenswarm",
        source_dir=str(tmp_path / "native/sources/jiuwenswarm"),
        python_executable=str(tmp_path / "native/venv/bin/python"),
    )
    # This checks preparation contracts; native environment/process acceptance is separate.
    monkeypatch.setattr(
        "corsi.agents.jiuwenswarm.environment.load_environment", lambda directory: native
    )
    checked = []

    def check(directory, **kwargs):
        checked.append(directory)
        return native

    monkeypatch.setattr("corsi.agents.jiuwenswarm.environment.check_environment", check)
    monkeypatch.setattr(data, "sources", lambda *args, **kwargs: raw)

    def unexpected_call(*args, **kwargs):
        raise AssertionError("Dataset/resource preparation must not execute a model")

    monkeypatch.setattr(
        "corsi.agents.jiuwenswarm.runner.JiuwenSwarmAdapter.run_task", unexpected_call
    )
    monkeypatch.setattr(
        "corsi.adapters.workers.jiuwenswarm.JiuwenSwarmWorker.aask", unexpected_call
    )

    destination = tmp_path / "prepared"
    plan = plan_experiment(config_path, destination)
    assert not destination.exists() and not checked
    path = prepare_profile(
        destination,
        backend="jiuwenswarm",
        source_dir=None,
        python_executable=None,
        environment=config["agent"]["environment"],
        dataset_cache=raw.parent,
        offline=True,
        cancelled=lambda: False,
        profile=plan["profile"],
        container_only=True,
    )
    assert not checked
    recipe = yaml.safe_load(path.read_text(encoding="utf-8"))
    expected = plan["recipe"]
    recipe["name"] = expected["name"]
    assert recipe == expected
    assert recipe["scope"] == dict(
        editable=["agent.yaml", "prompts/**", "skills/**"],
        readonly=[],
        no_access=list(harness("jiuwenswarm").no_access),
    )
    assert recipe["target"]["adapter"]["name"] == "AgentTarget"
    assert recipe["worker"] is None
    binding = resolve_reference(recipe["evaluation"]["benchmark"])
    assert binding["module"] == f"adapters.benchmarks.{name}.benchmark"
    assert binding["config"] == {"manifest": "dataset/manifest.json"}
    assert (
        rules(yaml.safe_load((destination / "source/components.yaml").read_bytes())) == DECLARATIONS
    )
    assert (destination / "source/prompts/system.md").read_text(encoding="utf-8") == config[
        "system_prompt"
    ] + "\n"
    options = plan["profile"]["dataset_plan"]["options"]
    if name in ("aime", "searchqa"):
        manifest, files, _ = data.build(raw, **options)
    else:
        manifest, files, _ = data.build(raw, name=name, **options)
    assert json.loads((destination / "dataset/manifest.json").read_bytes()) == manifest
    for split in ("train", "val", "test"):
        assert (destination / "dataset" / (split + ".jsonl")).read_bytes() == files[
            split + ".jsonl"
        ]


def test_aime_baseline_prepares_original_fixed_data_without_models(
    aime_source, tmp_path, monkeypatch
):
    from adapters.benchmarks.aime import data as aime_data

    _prepare("aime", aime_source, aime_data, tmp_path, monkeypatch)


def test_searchqa_baseline_prepares_original_context_without_models(
    searchqa_source, tmp_path, monkeypatch
):
    from adapters.benchmarks.searchqa import data as searchqa_data

    _prepare("searchqa", searchqa_source, searchqa_data, tmp_path, monkeypatch)


@pytest.fixture(name="aime_source")
def aime_source(tmp_path, monkeypatch):
    from adapters.benchmarks.aime import data as data

    raw = tmp_path / "raw"
    raw.mkdir()
    files = {}
    for year, count in ((2025, 8), (2026, 8)):
        payload = (
            b"\n".join(
                data.encode(
                    dict(id=i, problem=f"{year} problem {i}: what is {i}+1?", answer=str(i + 1))
                )
                for i in range(count)
            )
            + b"\n"
        )
        name = f"aime{year}.jsonl"
        (raw / name).write_bytes(payload)
        files[name] = dict(url="fixture", sha256=data.digest(payload))
    source = dict(benchmark="AIME", cache_key="fixture", license="fixture", files=files)
    monkeypatch.setattr(data, "definition", lambda: source)
    return raw
