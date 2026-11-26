# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""C YAML adapters reuse existing methods without changing A/B."""

from dataclasses import replace
from functools import partial

import pytest

from corsi.agents.registry import HARNESSES, harness
from corsi.kernel.runtime import operator_class
from corsi.run.evolution import compile_policy
from corsi.run.experiment import load_legacy_experiment as load_experiment
from corsi.run.native_methods import preflight
from tests.support.experiment_configs import write_config as _write_config

write_config = partial(_write_config, legacy=True)


@pytest.mark.parametrize("threshold", [float("nan"), float("inf"), -float("inf")])
def test_opro_nonfinite_score_threshold_is_rejected_before_preparation(tmp_path, threshold):
    path = tmp_path / "invalid-threshold.yaml"
    with pytest.raises(ValueError):
        write_config(
            path,
            method="opro",
            overrides=dict(orchestrator=dict(operators=dict(diagnose=dict(config=dict(score_threshold=threshold))))),
        )
        load_experiment(path)


@pytest.mark.parametrize("method,flow", [("opro", "batch"), ("ahe", "ahe")])
def test_native_method_freezes_concrete_bindings_and_attempt_units(method, flow, tmp_path):
    path = write_config(
        tmp_path / "method.yaml",
        method=method,
        overrides=dict(loop=dict(max_attempts=4)),
    )
    config = load_experiment(path)["config"]
    assert config["loop"]["max_attempts"] == 4
    selected = config["orchestrator"]
    expected = {
        "opro": ("OPROHistoryDiagnoser", "OPROInstructionMutator"),
        "ahe": ("AHEDebugger", "AHEMiniAgentMutator"),
    }[method]
    assert (
        tuple(selected["operators"][stage]["name"] for stage in ("diagnose", "optimize"))
        == expected
    )
    assert selected["use"] == flow
    if method == "opro":
        assert selected["operators"]["gate"]["name"] == "AgentGate"


@pytest.mark.parametrize("benchmark", ["searchqa", "hotpotqa"])
def test_opro_full_search_uses_official_rounds_and_per_call_deadlines(benchmark, tmp_path):
    baseline = load_experiment(
        write_config(
            tmp_path / "baseline.yaml", benchmark=benchmark, method="opro", mode="baseline"
        )
    )["config"]
    opro = load_experiment(
        write_config(tmp_path / "opro.yaml", benchmark=benchmark, method="opro")
    )["config"]
    assert opro["loop"]["total_timeout"] is None
    assert opro["agent"]["target"] == baseline["agent"]["target"]
    assert opro["benchmark"] == baseline["benchmark"]
    assert opro["evaluation"]["repetitions"] == baseline["evaluation"]["repetitions"]
    assert opro["loop"]["max_attempts"] == 5
    assert opro["orchestrator"]["config"]["candidate_count"] == 4


@pytest.mark.parametrize("method", ["gepa", "ace", "opro"])
def test_target_instruction_declaration_drives_all_method_bindings(tmp_path, monkeypatch, method):
    monkeypatch.setitem(
        HARNESSES, "miniagent", replace(harness("miniagent"), instruction_file="prompts/custom.md")
    )
    path = tmp_path / "custom.yaml"
    write_config(
        path,
        method=method,
        overrides=dict(evolution=dict(modules=dict(instruction=["prompts/custom.md"]))),
    )
    config = load_experiment(path)["config"]
    scope, operators = compile_policy(
        config,
        harness("miniagent").no_access,
        config["agent"]["components"],
        instruction_file=harness("miniagent").instruction_file,
    )
    assert scope["editable"] == ["prompts/custom.md"]
    for stage in ("diagnose", "optimize"):
        assert operators[stage]["config"]["optimization_object"]["paths"] == ["prompts/custom.md"]


@pytest.mark.parametrize("instruction", [None, "", "../escape.md", "tools/shell.py", "prompts/**"])
def test_invalid_target_instruction_is_rejected(tmp_path, monkeypatch, instruction):
    monkeypatch.setitem(
        HARNESSES, "miniagent", replace(harness("miniagent"), instruction_file=instruction)
    )
    with pytest.raises(ValueError):
        load_experiment(write_config(tmp_path / "invalid.yaml", method="gepa"))


@pytest.mark.parametrize(
    "declared,message",
    [
        ("prompts/missing.md", "missing from prepared resources"),
        ("prompts/alternate.md", "differs from the selected system prompt"),
    ],
)
def test_missing_or_unused_target_instruction_fails_during_offline_preparation(
    tmp_path, monkeypatch, declared, message
):
    from corsi.agents import miniagent

    seed = miniagent.materialize(tmp_path / "seed")
    (seed / "prompts/alternate.md").write_text("Unused instruction", encoding="utf-8")
    monkeypatch.setattr(miniagent, "RESOURCES", seed)
    monkeypatch.setitem(
        HARNESSES, "miniagent", replace(harness("miniagent"), instruction_file=declared)
    )
    path = tmp_path / "missing.yaml"
    write_config(
        path,
        method="gepa",
        dataset="sampled",
        overrides=dict(evolution=dict(modules=dict(instruction=[declared]))),
    )
    from corsi.adapters.benchmarks.registry import BENCHMARKS
    from corsi.run.experiment_run import execute
    from tests.support.resource_evolution import SyntheticBenchmark

    monkeypatch.setitem(BENCHMARKS, "searchqa", SyntheticBenchmark(**vars(BENCHMARKS["searchqa"])))
    from tests.support.resource_evolution import synthetic_source_plan

    synthetic_source_plan(monkeypatch)
    import yaml

    from tests.support.experiment_configs import write_single_config

    write_single_config(path, yaml.safe_load(path.read_text()))
    with pytest.raises(ValueError, match=message):
        execute(tmp_path / "experiment", config=path, offline=True, prepare_only=True)


@pytest.mark.parametrize(
    "method,mode", [("gepa", "population"), ("ace", "ace"), ("opro", "batch"), ("ahe", "ahe")]
)
@pytest.mark.parametrize("benchmark", ["searchqa", "hotpotqa"])
def test_public_method_pair_compiles_existing_mode_and_scope(tmp_path, method, mode, benchmark):
    from corsi.run.harness import _recipe

    configs = [
        load_experiment(
            write_config(
                tmp_path / (selected_mode + ".yaml"),
                benchmark=benchmark,
                method=method,
                mode=selected_mode,
            )
        )["config"]
        for selected_mode in ("evolution", "baseline")
    ]
    for config in configs:
        profile = dict(
            target=config["agent"]["target"],
            worker=config["agent"]["worker"],
            loop=config["loop"],
            evaluation=config["evaluation"],
            orchestrator=config["orchestrator"],
            evolution=config["evolution"],
            components=config["agent"]["components"],
        )
        recipe = _recipe(
            "miniagent",
            harness("miniagent"),
            {},
            profile,
            dict(
                benchmark=dict(
                    module="corsi.adapters.benchmarks.reference_answer",
                    name="ReferenceAnswerBenchmark",
                    config=dict(train="train.jsonl", gate="val.jsonl"),
                )
            ),
        )
        assert recipe["orchestrator"]["use"] == (
            mode if config["loop"]["max_attempts"] else "evaluation"
        )
        if method != "ahe" and config["loop"]["max_attempts"]:
            assert recipe["scope"]["editable"] == ["prompts/system.md"]
            for stage in ("diagnose", "optimize"):
                binding = recipe["orchestrator"]["operators"][stage]
                assert "method" not in binding["config"]
                operator_class(binding).normalize_config(binding["config"], base_dir=tmp_path)
        if config["loop"]["max_attempts"]:
            assert recipe["scope"]["no_access"] == ["components.yaml"]
        else:
            assert recipe["worker"] is None
            assert recipe["orchestrator"]["operators"] == {}
    assert configs[0]["benchmark"] == configs[1]["benchmark"]
    assert configs[0]["benchmark"]["name"] == benchmark
    assert configs[0]["agent"]["target"] == configs[1]["agent"]["target"]


def test_explicit_ahe_recipe_preserves_workswarm_and_configured_command(tmp_path):
    import yaml

    from corsi.run.native_methods import method_recipe

    recipe = tmp_path / "ahe.yaml"
    recipe.write_text(yaml.safe_dump(method_recipe("ahe")))
    config = tmp_path / "experiment.yaml"

    implicit = load_experiment(write_config(config, method="ahe"))["config"]
    assert implicit["orchestrator"]["operators"]["optimize"]["name"] == "AHEMiniAgentMutator"

    explicit = load_experiment(
        write_config(config, method="ahe", overrides=dict(recipe=str(recipe)))
    )["config"]
    optimize = explicit["orchestrator"]["operators"]["optimize"]
    assert optimize["name"] == "AHEAgenticMutator"
    assert optimize["config"]["agent"] == {"backend": "workswarm"}
    assert optimize["config"]["timeout"] == 1200

    agent = dict(backend="workswarm", args=["--custom"], model="editor-model")
    override = dict(operators=dict(optimize=dict(config=dict(agent=agent, timeout=45))))
    configured = load_experiment(write_config(
        config, method="ahe", overrides=dict(recipe=str(recipe), orchestrator=override)
    ))["config"]["orchestrator"]["operators"]["optimize"]
    assert configured["config"]["agent"] == agent
    assert configured["config"]["timeout"] == 45


def test_ahe_dependency_missing_and_baseline_needs_no_agent(monkeypatch, tmp_path):
    config = load_experiment(write_config(tmp_path / "ahe.yaml", method="ahe"))["config"]
    monkeypatch.setattr("shutil.which", lambda _: None)
    preflight(config)  # The built-in editor needs no external executable.
    config = load_experiment(
        write_config(
            tmp_path / "external.yaml",
            method="ahe",
            overrides=dict(
                orchestrator=dict(operators=dict(optimize=dict(
                    use="ahe_agentic_mutator",
                    config=dict(agent=dict(backend="workswarm", command="missing-editor"), timeout=40),
                ))),
            ),
        )
    )["config"]
    assert config["orchestrator"]["operators"]["optimize"]["name"] == "AHEAgenticMutator"
    with pytest.raises(ValueError, match="external Agent executable unavailable"):
        preflight(config)
    config["loop"]["max_attempts"] = 0
    preflight(config)


@pytest.mark.parametrize(
    "override",
    [
        dict(training=dict(num_epochs=1, batch_size=8)),
        dict(evolution=dict(search=dict(typo=True))),
        dict(evolution=dict(editable_components=["code"])),
        dict(evolution=dict(modules=dict(instruction=["prompts/alternate.md"]))),
    ],
)
def test_conflicting_schedule_unknown_parameters_and_resource_scope_rejected(tmp_path, override):
    config = tmp_path / "invalid.yaml"
    with pytest.raises(ValueError):
        write_config(config, method="gepa", overrides=override)
        load_experiment(config)


@pytest.mark.parametrize("method,stage", [("ahe", "gate"), ("ace", "select"), ("ace", "gate")])
@pytest.mark.parametrize("schema", [1, 2])
def test_experiment_rejects_explicit_unused_or_fixed_stage(tmp_path, method, stage, schema):
    import yaml

    from tests.support.experiment_configs import entry

    path = tmp_path / "method.yaml"
    patch = {"orchestrator": {"operators": {stage: {"use": "simple_hillclimb_gate"}}}}
    if schema == 1:
        write_config(path, method=method, overrides=patch)
    else:
        path.write_text(yaml.safe_dump(dict(entry(method=method), overrides=patch)))
    with pytest.raises(ValueError, match=rf"orchestrator.operators.{stage}"):
        load_experiment(path)


@pytest.mark.parametrize("backend", ["miniagent", "jiuwenswarm"])
def test_experiment_keeps_explicit_filter_in_resolved_flow(tmp_path, backend):
    import yaml

    from corsi.run.experiment_scope import query_experiment_scope
    from corsi.run.harness import _recipe
    from tests.support.experiment_configs import entry

    path = tmp_path / "ahe.yaml"
    binding = {"use": "syntax_check"}
    patch = {"orchestrator": {"operators": {"filter": binding}}}
    path.write_text(yaml.safe_dump(dict(entry(method="ahe", harness=backend), overrides=patch)))
    config = load_experiment(path)["config"]
    flow = config["orchestrator"]
    assert flow["use"] == "ahe"
    assert flow["operators"]["filter"] == binding
    assert set(flow["operators"]) == {"rollout", "diagnose", "optimize", "filter"}
    shown = query_experiment_scope(config, {})["selection"]
    assert shown["operators"]["filter"] == binding
    assert shown["operators"]["gate"] == {"use": "ahe_attribution_gate"}
    profile = dict(
        config,
        target=config["agent"]["target"],
        worker=config["agent"]["worker"],
        components=config["agent"]["components"],
        resources=config["agent"].get("resources", "text"),
    )
    assert _recipe(backend, harness(backend), {}, profile, {})["orchestrator"] == flow


def test_native_method_discards_inherited_default_stages_but_checks_local_ones(tmp_path):
    import yaml

    base = write_config(tmp_path / "base.yaml", method="component")
    native = write_config(tmp_path / "native.yaml", method="ace")
    policy = yaml.safe_load(native.read_text())["evolution"]
    patch = {"extends": base.name, "training": None, "evolution": policy}
    native.write_text(yaml.safe_dump(patch))
    assert set(load_experiment(native)["config"]["orchestrator"]["operators"]) == {
        "rollout",
        "diagnose",
        "optimize",
        "filter",
    }
    patch["orchestrator"] = {"operators": {"select": {"use": "greedy_best"}}}
    native.write_text(yaml.safe_dump(patch))
    with pytest.raises(ValueError, match="orchestrator.operators.select"):
        load_experiment(native)


def test_composed_experiment_overrides_selected_recipe_threshold(tmp_path):
    from pathlib import Path

    import yaml

    from corsi.run.native_methods import method_recipe
    from tests.support.experiment_configs import entry

    document = entry(method="gepa")
    method = yaml.safe_load(Path(document["method"]).read_text())
    method["recipe"] = "gepa.yaml"
    method_path = tmp_path / "method.yaml"
    method_path.write_text(yaml.safe_dump(method))
    template = method_recipe("gepa")
    template["orchestrator"]["config"]["max_metric_calls"] = 12
    recipe_path = tmp_path / "gepa.yaml"
    recipe_path.write_text(yaml.safe_dump(template))
    document["method"] = method_path.name
    document["overrides"] = {"orchestrator": {"config": {"max_metric_calls": 13}}}
    experiment_path = tmp_path / "experiment.yaml"
    experiment_path.write_text(yaml.safe_dump(document))
    resolved = load_experiment(experiment_path)
    assert resolved["config"]["orchestrator"]["config"]["max_metric_calls"] == 13
    assert "search" not in resolved["config"]["evolution"]
    assert resolved["sources"][-1]["path"] == str(recipe_path.resolve())


@pytest.mark.usefixtures("local_component_checks")
@pytest.mark.parametrize("recipe_filter", ["declared_change_paths", "syntax_check"])
@pytest.mark.parametrize("schema", [1, 2])
@pytest.mark.parametrize("bad_field", [None, "confg", "metering"])
def test_explicit_ahe_filter_adapts_after_selection(
    tmp_path, schema, recipe_filter, bad_field, recipe_config
):
    import sys

    import yaml

    from corsi.kernel.recipe import RecipeError, normalize_recipe
    from corsi.run.experiment import plan_experiment
    from corsi.run.experiment_scope import query_experiment_scope
    from corsi.run.native_methods import method_recipe
    from tests.support.experiment_configs import entry

    recipe = method_recipe("ahe")
    recipe["orchestrator"]["operators"]["rollout"]["metering"] = "none"
    recipe["orchestrator"]["operators"]["diagnose"]["metering"] = "gateway"
    recipe_config["orchestrator"] = recipe["orchestrator"]
    direct = normalize_recipe(recipe_config, base_dir=tmp_path, components=False).config
    assert direct["orchestrator"]["operators"]["rollout"]["metering"] == "none"
    # An option belonging to the replaced SyntaxCheck must not leak into the new Filter.
    recipe["orchestrator"]["operators"]["filter"] = dict(
        use=recipe_filter,
        **(
            {"config": {"required_entries": {"outside.py": True}}}
            if recipe_filter == "syntax_check"
            else {}
        ),
    )
    (tmp_path / "ahe.yaml").write_text(yaml.safe_dump(recipe))
    path = tmp_path / "experiment.yaml"
    config = {"python_version": list(sys.version_info[:2])}
    selected_binding = {
        "use": "declared_change_paths",
        "metering": "external",
        "confg" if bad_field == "confg" else "config": config,
    }
    if bad_field == "metering":
        selected_binding["metering"] = "invalid"
    override = {"orchestrator": {"operators": {"filter": selected_binding}}}
    if schema == 1:
        write_config(path, method="ahe", overrides=dict(override, recipe="ahe.yaml"))
    else:
        document = entry(method="ahe")
        from pathlib import Path

        fragment = yaml.safe_load(Path(document["method"]).read_text())
        (tmp_path / "method.yaml").write_text(yaml.safe_dump(dict(fragment, recipe="ahe.yaml")))
        path.write_text(yaml.safe_dump(dict(document, method="method.yaml", overrides=override)))
    if bad_field:
        reason = "Unknown field" if bad_field == "confg" else "Expected gateway, external or none"
        issue = dict(path=f"orchestrator.operators.filter.{bad_field}", reason=reason)
        recipe_config["orchestrator"]["operators"]["filter"] = selected_binding
        with pytest.raises(RecipeError) as direct_error:
            normalize_recipe(recipe_config, base_dir=tmp_path, components=False)
        assert issue in direct_error.value.errors
        with pytest.raises(ValueError) as experiment_error:
            load_experiment(path)
        assert str(experiment_error.value) == f"{issue['path']}: {issue['reason']}"
        return
    effective = load_experiment(path)["config"]
    selected = effective["orchestrator"]["operators"]["filter"]
    assert selected["name"] == "HarnessGuard"
    assert selected["config"]["python_version"] == config["python_version"]
    assert query_experiment_scope(effective, {})["selection"]["operators"]["filter"] == selected
    from tests.support.experiment_fixture_builder import write_fixture

    migrated = tmp_path / "single.yaml"
    write_fixture(path, migrated)
    plan = plan_experiment(migrated, tmp_path / "planned")
    frozen = normalize_recipe(plan["recipe"], base_dir=plan["base_dir"]).config["orchestrator"][
        "operators"
    ]
    assert frozen["filter"]["name"] == "HarnessGuard"
    assert frozen["filter"]["config"]["python_version"] == config["python_version"]
    assert frozen["filter"]["metering"] == "external"
    for stage in ("rollout", "diagnose"):
        assert frozen[stage]["metering"] == direct["orchestrator"]["operators"][stage]["metering"]
    assert frozen["gate"]["name"] == "AHEAttributionGate"


def test_parameter_overrides_report_resource_conflict_at_the_field(tmp_path):
    override = dict(
        orchestrator=dict(
            operators=dict(
                optimize=dict(
                    config=dict(
                        optimization_object=dict(kind="instruction", paths=["prompts/other.md"])
                    )
                )
            )
        )
    )
    path = write_config(tmp_path / "conflict.yaml", method="gepa", overrides=override)
    with pytest.raises(
        ValueError, match=r"orchestrator.operators.optimize.config.optimization_object.*Harness"
    ):
        load_experiment(path)


@pytest.mark.parametrize("method", ["gepa", "ace", "ahe", "opro"])
def test_zero_attempt_native_experiment_assembles_evaluation_only(tmp_path, method):
    path = write_config(
        tmp_path / "experiment.yaml", method=method, overrides={"loop": {"max_attempts": 0}}
    )
    resolved = load_experiment(path)["config"]
    assert resolved["evolution"]["strategy"] == method
    assert resolved["orchestrator"]["operators"] == {}


@pytest.mark.parametrize("start_with_custom", (False, True))
def test_custom_optimize_binding_is_concrete_in_lab_preview(tmp_path, start_with_custom):
    import yaml

    from corsi.run.experiment_scope import query_experiment_scope
    from corsi.run.native_methods import method_recipe

    custom = {"module": "library.operators.optimize.direct_llm_patch", "name": "DirectLLMPatch"}
    options = {}
    if start_with_custom:
        recipe = method_recipe("ace")
        recipe["orchestrator"]["operators"]["optimize"] = dict(
            custom, config=dict(evidence_chars=800)
        )
        (tmp_path / "ace.yaml").write_text(yaml.safe_dump(recipe))
        options["recipe"] = "ace.yaml"
    optimize = dict(
        use="direct_llm_patch", config=dict(objective="Custom objective"), metering="none"
    )
    path = write_config(
        tmp_path / "custom.yaml",
        method="ace",
        overrides=dict(options, orchestrator=dict(operators=dict(optimize=optimize))),
    )
    config = load_experiment(path)["config"]
    binding = config["orchestrator"]["operators"]["optimize"]
    expected = dict(optimize["config"], **({"evidence_chars": 800} if start_with_custom else {}))
    assert binding == dict(custom, config=expected, metering="none")
    assert query_experiment_scope(config, {})["selection"]["operators"]["optimize"] == binding
