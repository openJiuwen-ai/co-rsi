# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Harness capability, actual Worker and frozen native configuration assembly."""

from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from corsi.adapters.shared.native_options import normalize_native
from corsi.agents.registry import HARNESSES, harness
from corsi.run.experiment import load_experiment, plan_experiment
from corsi.run.harness import prepare_profile, target_configuration
from tests.support.benchmark_sources import searchqa_source as searchqa_source
from tests.support.experiment_configs import configuration, write_config
from tests.support.jiuwenswarm_methods_fixtures import _native
from tests.support.paths import PROJECT

ROOT = PROJECT / "experiments"


METHODS = {"gepa": "population", "ace": "ace", "opro": "batch", "ahe": "ahe"}


BENCHMARKS = ("aime", "searchqa", "hotpotqa", "nq", "triviaqa", "musique")


@pytest.mark.parametrize("name", BENCHMARKS)
def test_generic_evolution_preserves_the_baseline_task_and_dataset(name, tmp_path):
    baseline = load_experiment(
        write_config(
            tmp_path / "baseline.yaml",
            benchmark=name,
            mode="baseline",
            harness="jiuwenswarm",
            dataset="sampled",
        )
    )["config"]
    evolved = load_experiment(
        write_config(
            tmp_path / "evolution.yaml", benchmark=name, harness="jiuwenswarm", dataset="sampled"
        )
    )["config"]
    assert {key: value for key, value in evolved["agent"].items() if key != "worker"} == {
        key: value for key, value in baseline["agent"].items() if key != "worker"
    }
    expected_worker = dict(
        baseline["agent"]["worker"],
        backend="jiuwenswarm",
        operations=["ask", "edit"],
    )
    if name in ("hotpotqa", "musique"):
        expected_worker.update(max_tokens=65536, timeout=900)
    assert evolved["agent"]["worker"] == expected_worker
    assert evolved["benchmark"] == baseline["benchmark"]
    assert evolved["evaluation"] == baseline["evaluation"]
    assert evolved["system_prompt"] == baseline["system_prompt"]
    batch = evolved["training"]["batch_size"]
    assert (
        evolved["loop"]["max_attempts"]
        == (evolved["benchmark"]["counts"]["train"] + batch - 1) // batch
    )
    assert evolved["evolution"]["strategy"] == "component_rca"


@pytest.mark.parametrize(
    "override",
    [
        dict(
            agent=dict(components={"prompt": ["prompts/system.md"], "config": ["agent.yaml"]}),
            evolution=dict(readonly_components=["config"]),
        ),
        dict(
            agent=dict(components={"prompt": ["prompts/system.md"], "skill": ["skills/**"]}),
            evolution=dict(readonly_components=["skill"]),
        ),
        dict(evolution=dict(readonly_components=["prompt"])),
    ],
)
def test_restricted_evolution_cannot_expand_reads_or_writes(tmp_path, override):
    path = tmp_path / "invalid.yaml"
    with pytest.raises(ValueError):
        write_config(path, harness="jiuwenswarm", dataset="sampled", overrides=override)
        load_experiment(path)


def test_registered_capability_is_required_even_for_a_valid_policy(monkeypatch, tmp_path):
    monkeypatch.setitem(
        HARNESSES, "jiuwenswarm", replace(harness("jiuwenswarm"), evolution_profiles=())
    )
    with pytest.raises(ValueError, match="not enabled for evolution"):
        load_experiment(
            write_config(tmp_path / "evolution.yaml", harness="jiuwenswarm", dataset="sampled")
        )
    baseline = configuration(mode="baseline", harness="jiuwenswarm", dataset="sampled")
    # V1 Task-only baselines may omit a policy. V2's static resource policy is
    # tested separately and must not relax this legacy capability boundary.
    baseline.pop("evolution")
    baseline.pop("training")
    baseline["orchestrator"]["operators"].update(
        diagnose=dict(module="corsi.adapters.operators.native_agent", name="NativeDiagnose"),
        optimize=dict(module="corsi.adapters.operators.native_agent", name="NativeOptimize"),
    )
    path = tmp_path / "baseline.yaml"
    path.write_text(yaml.safe_dump(baseline), encoding="utf-8")
    from tests.support.experiment_configs import write_single_config

    write_single_config(path, yaml.safe_load(path.read_text()))
    assert load_experiment(path)["config"]["loop"]["max_attempts"] == 0


def test_baseline_mode_cannot_enable_evolution_through_attempt_override(tmp_path):
    path = write_config(
        tmp_path / "invalid.yaml", mode="baseline", harness="jiuwenswarm", dataset="sampled"
    )
    value = yaml.safe_load(path.read_text())
    value["loop"]["max_attempts"] = 1
    path.write_text(yaml.safe_dump(value), encoding="utf-8")
    with pytest.raises(ValueError, match=r"orchestrator.use.*loop.max_attempts"):
        load_experiment(path)


def test_jiuwen_and_current_miniagent_method_assembly_coexist(tmp_path, monkeypatch):
    metadata = dict(
        backend="jiuwenswarm",
        source_dir=str(tmp_path / "native/sources/jiuwenswarm"),
        python_executable=str(tmp_path / "native/venv/bin/python"),
    )
    monkeypatch.setattr(
        "corsi.agents.jiuwenswarm.environment.load_environment", lambda directory: metadata
    )
    for method in ("opro", "ahe"):
        jiuwen = plan_experiment(
            write_config(
                tmp_path / ("jiuwen-" + method + ".yaml"),
                method=method,
                harness="jiuwenswarm",
                dataset="sampled",
            ),
            tmp_path / ("jiuwen-" + method),
        )
        assert jiuwen["recipe"]["orchestrator"]["use"] == METHODS[method]
        mini = plan_experiment(
            write_config(tmp_path / ("mini-" + method + ".yaml"), method=method),
            tmp_path / ("mini-" + method),
        )
        assert mini["recipe"]["orchestrator"]["use"] == METHODS[method]


def test_jiuwen_container_target_with_ahe_editor_needs_no_host_environment(tmp_path):
    from corsi.contracts.models import TrainTask
    from corsi.doctor import diagnose
    from corsi.kernel.recipe import normalize_recipe
    from library.operators.rollout.full_or_random_sampler import FullOrRandomSampler

    path = ROOT / "harness-method-comparison" / "jiuwenswarm-searchqa-ahe.yaml"
    plan = plan_experiment(path, tmp_path / "planned")
    target = plan["recipe"]["target"]["adapter"]["config"]
    worker = plan["recipe"]["worker"]["client"]
    assert target["backend"] == "jiuwenswarm"
    assert target["container_image"] == "corsi-jiuwenswarm:latest"
    assert {"environment", "source_dir", "python_executable"}.isdisjoint(target)
    assert worker["name"] == "AgentClient"
    assert worker["config"]["backend"] == "miniagent"
    assert worker["config"]["container_image"] == "corsi-corsi:latest"
    assert worker["config"]["edit_max_turns"] == 30
    assert worker["config"]["edit_timeout"] == 1200
    config = plan["resolved"]["config"]
    assert config["benchmark"]["counts"] == {"train": 32, "val": 16, "test": 32}
    assert config["benchmark"]["seed"] == 42
    assert config["loop"]["max_attempts"] == 4
    flow = normalize_recipe(plan["recipe"], base_dir=tmp_path).config["orchestrator"]
    assert flow["config"]["max_steps"] == 4
    assert flow["config"]["debugger_max_tasks"] == 8
    sampler = flow["operators"]["rollout"]
    assert sampler["name"] == "FullOrRandomSampler"
    tasks = [TrainTask(f"train-{index}", "question") for index in reversed(range(32))]
    rollout = FullOrRandomSampler(**sampler["config"]).plan_rollout(None, tasks, (), None)
    assert rollout.task_ids == tuple(task.task_id for task in tasks)
    assert flow["operators"]["gate"]["name"] == "AHEAttributionGate"
    checks = diagnose(experiment=path, components=True, run_dir=tmp_path)["checks"]
    assert next(row for row in checks if row["id"] == "config.components")["status"] == "pass"


@pytest.mark.parametrize("method,sampler", [
    ("component", "EpochBatchSampler"),
    ("gepa", "GEPAMinibatchSampler"),
    ("ace", "ACETaskStreamSampler"),
    ("opro", "FullOrRandomSampler"),
])
def test_official_jiuwen_methods_prepare_container_worker_without_host_paths(tmp_path, method, sampler):
    from corsi.kernel.recipe import normalize_recipe
    from corsi.run.broker_environment import requirements, required_capabilities

    path = ROOT / "harness-method-comparison" / f"jiuwenswarm-searchqa-{method}.yaml"
    config = yaml.safe_load(path.read_bytes())
    config["agent"]["worker"]["execution"] = "broker"
    plan = plan_experiment(path, tmp_path, frozen=load_experiment(
        path, content=yaml.safe_dump(config).encode()
    ))
    recipe = normalize_recipe(plan["recipe"], base_dir=tmp_path).config
    worker = recipe["worker"]["client"]["config"]
    assert worker["container_image"] == "corsi-jiuwenswarm:latest"
    assert worker["backend"] == "jiuwenswarm"
    assert all(worker[key] is None for key in ("environment", "source_dir", "python_executable"))
    assert recipe["orchestrator"]["operators"]["rollout"]["name"] == sampler
    assert "jiuwenswarm_worker" in required_capabilities(list(requirements(recipe)))


def test_jiuwen_ahe_compatibility_keeps_custom_operator_bindings_visible(tmp_path):
    source = ROOT / "harness-method-comparison" / "jiuwenswarm-searchqa-ahe.yaml"
    config = yaml.safe_load(source.read_text())
    operators = config["orchestrator"]["operators"]
    path = tmp_path / "derived-ahe.yaml"
    config["name"] = "derived-ahe"
    config["benchmark"]["counts"] = {"train": 2, "val": 1, "test": 1}
    operators["gate"] = {"use": "ahe_attribution_gate", "config": {}}
    plan = plan_experiment(path, tmp_path / "prepared", frozen=load_experiment(
        path, content=yaml.safe_dump(config).encode()
    ))
    flow = plan["recipe"]["orchestrator"]
    assert flow["operators"]["rollout"] == {"use": "full_or_random_sampler"}
    assert "gate" not in flow["operators"]
    operators["gate"] = {"use": "simple_hillclimb_gate"}
    with pytest.raises(ValueError, match="gate.*fixed"):
        load_experiment(path, content=yaml.safe_dump(config).encode())
    del operators["gate"]
    operators["rollout"]["config"] = {"batch_size": 2, "num_epochs": 1, "seed": 42}
    resolved = load_experiment(path, content=yaml.safe_dump(config).encode())
    assert resolved["config"]["orchestrator"]["operators"]["rollout"] == operators["rollout"]


def test_all_search_modes_prepare_identical_initial_resource_bytes(
    searchqa_source, tmp_path, monkeypatch
):
    metadata = _native(tmp_path, monkeypatch)
    monkeypatch.setattr(
        "corsi.agents.jiuwenswarm.environment.check_environment",
        lambda *args, **kwargs: dict(metadata, backend="jiuwenswarm"),
    )
    monkeypatch.setattr(
        "corsi.adapters.benchmarks.searchqa.data.sources", lambda *args, **kwargs: searchqa_source
    )
    sources = []
    selections = [("component", "baseline"), ("component", "evolution")] + [
        (method, "evolution") for method in METHODS
    ]
    for index, (method, mode) in enumerate(selections):
        path = tmp_path / f"config-{index}.yaml"
        write_config(
            path,
            method=method,
            mode=mode,
            harness="jiuwenswarm",
            dataset="sampled",
            overrides=dict(benchmark=dict(counts=dict(train=1, gate=1, sealed=1))),
        )
        destination = tmp_path / f"prepared-{index}"
        plan = plan_experiment(path, destination)
        prepare_profile(
            destination,
            backend="jiuwenswarm",
            source_dir=None,
            python_executable=None,
            environment=plan["resolved"]["config"]["agent"]["environment"],
            dataset_cache=searchqa_source.parent,
            offline=True,
            cancelled=lambda: False,
            scenario="searchqa",
            profile=plan["profile"],
        )
        sources.append(
            {
                file.relative_to(destination / "source").as_posix(): file.read_bytes()
                for file in (destination / "source").rglob("*")
                if file.is_file()
            }
        )
    assert all(source == sources[0] for source in sources)


@pytest.mark.parametrize(
    "changed",
    [None, "environment", "source_dir", "python_executable", "max_calls", "container_image"],
)
def test_transfer_compares_the_complete_target_after_metadata_resolution(
    tmp_path, monkeypatch, changed
):
    metadata = _native(tmp_path, monkeypatch)
    baseline = load_experiment(
        write_config(
            tmp_path / "baseline.yaml",
            benchmark="nq",
            mode="baseline",
            harness="jiuwenswarm",
            dataset="sampled",
        )
    )["config"]
    native = {key: metadata[key] for key in ("source_dir", "python_executable")}
    native["environment"] = baseline["agent"]["environment"]
    expected = normalize_native(
        target_configuration("jiuwenswarm", native, baseline["agent"]["target"]), ROOT
    )
    source = deepcopy(expected)
    if changed:
        source[changed] = (
            expected["max_calls"] + 1 if changed == "max_calls" else "different-runtime-identity"
        )
    order = []

    def load(directory):
        order.append("environment")
        return metadata

    def selected(directory, requested):
        order.append("source")
        assert requested == ["prompt"]
        return (
            dict(
                target_adapter=dict(
                    module="corsi.adapters.targets.harness.legacy",
                    name="SnapshotHarness",
                    config=source,
                )
            ),
            {},
            {},
        )

    monkeypatch.setattr("corsi.agents.jiuwenswarm.environment.load_environment", load)
    monkeypatch.setattr("corsi.run.resource_transfer.selected_resources", selected)
    path = tmp_path / "transfer.yaml"
    write_config(
        path,
        benchmark="nq",
        mode="baseline",
        harness="jiuwenswarm",
        dataset="sampled",
        overrides=dict(transfer_from=str(tmp_path / "source-run"), transfer_resources=["prompt"]),
    )
    if changed:
        with pytest.raises(ValueError, match="identical Task"):
            plan_experiment(path, tmp_path / "not-created")
    else:
        plan = plan_experiment(path, tmp_path / "not-created")
        assert normalize_native(plan["recipe"]["target"]["adapter"]["config"], ROOT) == expected
    assert order == ["environment", "source"]


@pytest.mark.parametrize(
    "target_backend,worker_backend,separate",
    [
        ("jiuwenswarm", "jiuwenswarm", False),
        ("jiuwenswarm", "jiuwenswarm", True),
        ("miniagent", "jiuwenswarm", True),
    ],
)
def test_plan_and_doctor_read_the_selected_runtime_metadata(
    tmp_path, monkeypatch, target_backend, worker_backend, separate
):
    from corsi.doctor import environment_checks

    target_root = tmp_path / "target-env"
    worker_root = tmp_path / "worker-env" if separate else target_root
    for root in {target_root, worker_root}:
        (root / "sources/jiuwenswarm").mkdir(parents=True)
        interpreter = root / "venv/bin/python"
        interpreter.parent.mkdir(parents=True)
        interpreter.touch()
        interpreter.chmod(0o700)
    reads = []
    selected_backend = worker_backend

    def load(directory):
        directory = Path(directory)
        reads.append(directory)
        return dict(
            backend=selected_backend,
            source_dir=str(directory / "sources/jiuwenswarm"),
            python_executable=str(directory / "venv/bin/python"),
        )

    def forbidden(*args, **kwargs):
        pytest.fail("A planning or Doctor path started the backend probe")

    monkeypatch.setattr("corsi.agents.jiuwenswarm.environment.load_environment", load)
    monkeypatch.setattr("corsi.agents.jiuwenswarm.environment.check_environment", forbidden)
    agent = dict(environment=str(target_root)) if target_backend == "jiuwenswarm" else {}
    path = write_config(
        tmp_path / "env.yaml",
        harness=target_backend,
        dataset="sampled",
        overrides=dict(agent=agent),
    )
    if separate:
        config = yaml.safe_load(path.read_text())
        worker_options = configuration(harness=worker_backend, dataset="sampled")["agent"]["worker"]
        config["agent"]["worker"] = dict(
            worker_options, backend=worker_backend, environment=str(worker_root)
        )
        path.write_text(yaml.safe_dump(config))
    recipe = plan_experiment(path, tmp_path / "planned")["recipe"]
    expected_reads = ([target_root] if target_backend == "jiuwenswarm" and not separate else []) + (
        [worker_root] if separate else []
    )
    assert reads == expected_reads
    target = recipe["target"]["adapter"]["config"]
    worker = recipe["worker"]["client"]["config"]
    assert target["backend"] == target_backend
    assert target.get("environment") == (
        str(target_root) if target_backend == "jiuwenswarm" and not separate else None
    )
    assert worker["backend"] == worker_backend
    assert worker["environment"] == str(worker_root)
    assert worker["source_dir"] == str(worker_root / "sources/jiuwenswarm")
    assert worker["python_executable"] == str(worker_root / "venv/bin/python")

    checks = environment_checks(recipe, include_host=False)
    assert (
        "managed backend metadata"
        not in next(row for row in checks if row["id"] == "agent.backend")["evidence"]["missing"]
    )
    selected_backend = "miniagent"
    with pytest.raises(ValueError, match="Backend differs from managed environment"):
        plan_experiment(path, tmp_path / "planned")
    checks = environment_checks(recipe, include_host=False)
    assert (
        "managed backend metadata"
        in next(row for row in checks if row["id"] == "agent.backend")["evidence"]["missing"]
    )

def test_builtin_ahe_preview_and_frozen_recipe_share_edit_selection(tmp_path):
    path = ROOT / "harness-method-comparison/jiuwenswarm-searchqa-ahe.yaml"
    raw = yaml.safe_load(path.read_bytes())
    raw["agent"]["worker"].update(edit_max_turns=9, edit_timeout=321)
    del raw["agent"]["worker"]["timeout"]
    del raw["agent"]["target"]["timeout"]
    authored = tmp_path / "ahe.yaml"
    authored.write_text(yaml.safe_dump(raw))
    resolved = load_experiment(authored)
    assert resolved["roles"]["target"]["backend"] == "jiuwenswarm"
    assert resolved["roles"]["worker"]["operations"]["edit"]["max_turns"] == 9
    assert resolved["roles"]["worker"]["operations"]["edit"]["timeout"] == 321
    assert resolved["roles"]["worker"]["operations"]["ask"]["max_turns"] == 1
    assert resolved["config"]["agent"]["worker"]["timeout"] == 120
    assert resolved["config"]["agent"]["target"]["timeout"] == 120
    authored.unlink()
    plan = plan_experiment(authored, tmp_path / "input", frozen=resolved)
    options = plan["recipe"]["worker"]["client"]["config"]
    assert options["backend"] == "miniagent"
    assert options["container_image"] == resolved["roles"]["worker"]["image"]
    assert options["edit_max_turns"] == 9 and options["edit_timeout"] == 321
    assert not (tmp_path / "input").exists()
