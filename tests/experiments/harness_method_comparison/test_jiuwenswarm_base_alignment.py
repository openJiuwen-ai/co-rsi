# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Both Harnesses share measured budgets without sharing their native abilities."""

import shutil

import pytest
import yaml

from corsi.run.experiment import load_legacy_experiment as load_experiment
from tests.support.paths import PROJECT

pytestmark = pytest.mark.unit
EXPERIMENTS = PROJECT / "experiments"
BENCHMARKS = ("aime", "searchqa", "hotpotqa", "nq", "triviaqa", "musique")


@pytest.fixture
def experiments(tmp_path):
    destination = tmp_path / "experiments"
    comparison = PROJECT / "tests/fixtures/experiment-composition"
    for folder in ("datasets", "methods"):
        shutil.copytree(comparison / folder, destination / folder)
    agents = EXPERIMENTS.parent / "src/corsi/agents"
    local = destination / "_base"
    local.mkdir()
    for backend in ("miniagent", "jiuwenswarm"):
        (destination / backend).mkdir()
        shutil.copy(agents / backend / f"components-{backend}.yaml", local)
        source = "miniagent-runtime.yaml" if backend == "miniagent" else "jiuwenswarm.yaml"
        shutil.copy(agents / backend / source, local / f"{backend}.yaml")
    return destination


def selected(root, backend, benchmark, *, method="component", mode="baseline", source="sampled"):
    if benchmark not in ("aime", "searchqa"):
        source = "local"
    path = root / backend / ("alignment-" + benchmark + "-" + method + "-" + mode + ".yaml")
    value = dict(
        schema_version=2,
        name="alignment-" + backend + "-" + benchmark,
        harness="../_base/" + backend + ".yaml",
        dataset="../datasets/" + source + "/" + benchmark + ".yaml",
        method="../methods/" + method + ".yaml",
        mode=mode,
    )
    path.write_text(yaml.safe_dump(value, sort_keys=False), encoding="utf-8")
    return load_experiment(path)["config"]


def common_budgets(config):
    target = config["agent"]["target"]
    return {
        key: target[key]
        for key in (
            "max_tokens",
            "max_retry_tokens",
            "max_turns",
            "max_calls",
            "timeout",
            "failure_policy",
            "reasoning_effort",
            "model_env",
            "api_key_env",
            "base_url_env",
            "model_only_network",
            "trusted_model_gateway",
            "upstream_stream",
        )
    }


@pytest.mark.parametrize("benchmark", BENCHMARKS)
def test_same_sampled_baseline_has_equal_budgets_and_original_dataset(experiments, benchmark):
    mini, jiuwen = [
        selected(experiments, backend, benchmark) for backend in ("miniagent", "jiuwenswarm")
    ]
    assert common_budgets(mini) == common_budgets(jiuwen)
    target = jiuwen["agent"]["target"]
    high_budget = benchmark in ("hotpotqa", "musique")
    assert (target["max_tokens"], target["timeout"], jiuwen["evaluation"]["execution_timeout"]) == (
        (32768, 600, 720) if high_budget else (16384, 300, 420)
    )
    assert target["max_turns"] == 10 and target["max_calls"] == 11
    assert mini["evaluation"] == jiuwen["evaluation"]
    assert mini["loop"] == jiuwen["loop"]
    assert mini["benchmark"] == jiuwen["benchmark"]
    assert mini["system_prompt"] == jiuwen["system_prompt"]
    assert mini["loop"]["max_attempts"] == jiuwen["loop"]["max_attempts"] == 0
    assert mini["training"] is jiuwen["training"] is None
    assert jiuwen["benchmark"]["counts"]["test"] == {"aime": 20, "searchqa": 32}.get(benchmark, 2)


@pytest.mark.parametrize("benchmark", BENCHMARKS)
def test_gepa_baseline_uses_same_larger_answer_budget(experiments, benchmark):
    mini, jiuwen = [
        selected(experiments, backend, benchmark, method="gepa")
        for backend in ("miniagent", "jiuwenswarm")
    ]
    assert common_budgets(mini) == common_budgets(jiuwen)
    target = jiuwen["agent"]["target"]
    assert (target["max_tokens"], target["timeout"], jiuwen["evaluation"]["execution_timeout"]) == (
        32768,
        600,
        720,
    )
    assert mini["evaluation"] == jiuwen["evaluation"]
    # An independent baseline retains no active optimizer or search Worker.
    assert mini["loop"]["max_attempts"] == jiuwen["loop"]["max_attempts"] == 0
    assert mini["training"] is jiuwen["training"] is None


@pytest.mark.parametrize(
    "method,benchmark",
    [
        ("component", "hotpotqa"),
        ("component", "musique"),
        ("gepa", "searchqa"),
        ("gepa", "hotpotqa"),
    ],
)
def test_evolution_worker_public_budget_matches_without_replacing_native_client(
    experiments, method, benchmark
):
    mini, jiuwen = [
        selected(experiments, backend, benchmark, method=method, mode="evolution")
        for backend in ("miniagent", "jiuwenswarm")
    ]
    workers = [config["agent"]["worker"] for config in (mini, jiuwen)]
    assert [
        (worker["max_tokens"], worker["timeout"], worker["reasoning_effort"]) for worker in workers
    ] == [(65536, 900, "high"), (65536, 900, "high")]
    assert workers[1]["max_turns"] == 1 and workers[1]["max_calls"] == 4
    assert workers[1]["model_api"] == "auto"
    assert not set(workers[1]) & {"type", "name", "resources", "container_image", "llm_max_retries"}
    assert jiuwen["evolution"]["editable_components"] == (
        ["prompt", "skill", "config"] if method == "component" else ["prompt"]
    )
    assert jiuwen["evolution"]["readonly_components"] == []


def test_aligned_task_limits_keep_harness_specific_permissions_and_api(experiments):
    mini, jiuwen = [
        selected(experiments, backend, "searchqa") for backend in ("miniagent", "jiuwenswarm")
    ]
    left, right = mini["agent"], jiuwen["agent"]
    assert left["resources"] == "benchmark-evolution" and right["resources"] == "resources"
    assert left["target"]["enable_file_tools"] is True
    assert "enable_file_tools" not in right["target"] and "llm_max_retries" not in right["target"]
    assert (
        left["target"]["model_api"] == "chat_completions" and right["target"]["model_api"] == "auto"
    )
    assert right["target"]["prompt_profile"] == "qa_skill_v1"
    assert right["worker"]["reasoning_effort"] == "high" and right["worker"]["max_calls"] == 4
    assert jiuwen["evolution"]["editable_components"] == ["prompt", "skill", "config"]


def test_search_hard_protocol_is_shared_only_for_sampled_skillopt_source(experiments):
    for backend in ("miniagent", "jiuwenswarm"):
        sampled = selected(experiments, backend, "searchqa")
        fixed = selected(experiments, backend, "searchqa", source="local")
        assert sampled["benchmark"]["source"] == "skillopt2000"
        assert sampled["benchmark"]["scoring"] == "skillopt_hard_f1"
        assert fixed["benchmark"]["source"] == "local"
        assert fixed["benchmark"]["scoring"] == "text_em_f1"
