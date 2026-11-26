# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Frozen selection, CLI action and source method proof boundaries."""

import hashlib
import json
from copy import deepcopy

import pytest
import yaml

from corsi.run import experiment_run
from corsi.run.experiment_composition import composition_sha
from corsi.run.resource_transfer import source_method


def frozen(mode="baseline", method="ace"):
    config = dict(
        schema_version=1,
        name="frozen",
        agent=dict(backend="miniagent"),
        loop=dict(max_attempts=1 if mode == "evolution" else 0),
        training=None,
        evolution=dict(strategy=method if mode == "evolution" else "bounded_patch"),
        benchmark=dict(name="searchqa", counts=dict(train=1, val=1, test=1)),
    )
    if mode == "transfer":
        config["transfer_from"] = "/frozen/source/run"
    references = {
        role: dict(path="/removed/" + role + ".yaml", sha256=str(index) * 64)
        for index, role in enumerate(("harness", "dataset", "method"))
    }
    composition = dict(
        mode=mode, method_id=method, harness_backend="miniagent", references=references
    )
    return dict(
        schema_version=2,
        config=config,
        sources=list(references.values()),
        composition=composition,
        sha256=composition_sha(config, composition),
    )


def managed(root, resolved):
    (root / "reports").mkdir(parents=True)
    (root / "reports/experiment.yaml").write_text(
        yaml.safe_dump(resolved["config"]), encoding="utf8"
    )
    (root / "reports/experiment.json").write_text(
        json.dumps(dict(schema_version=1, layout="corsi.experiment.v1", experiment=resolved)),
        encoding="utf8",
    )


def test_frozen_v2_does_not_reopen_removed_configuration_references(tmp_path, monkeypatch):
    resolved = frozen()
    managed(tmp_path, resolved)
    from corsi.run import experiment

    monkeypatch.setattr(
        experiment, "load_experiment", lambda _: pytest.fail("Must not resolve author YAML")
    )
    assert experiment_run._configuration(tmp_path) == tmp_path / "reports/experiment.yaml"


@pytest.mark.parametrize("change", ["method", "metadata_config", "reference"])
def test_frozen_selection_and_configuration_cannot_be_changed_independently(
    tmp_path, monkeypatch, change
):
    resolved = frozen()
    altered = deepcopy(resolved)
    if change == "method":
        altered["composition"]["method_id"] = "opro"
    elif change == "reference":
        altered["sources"] = deepcopy(resolved["sources"])
        altered["composition"]["references"]["method"]["sha256"] = "f" * 64
    else:
        altered["config"]["name"] = "changed"
    managed(tmp_path, altered)
    (tmp_path / "reports/experiment.yaml").write_text(
        yaml.safe_dump(resolved["config"]), encoding="utf8"
    )
    with pytest.raises(ValueError, match="Frozen"):
        experiment_run._configuration(tmp_path)


def test_frozen_yaml_replacement_cannot_redirect_resume_to_current_refs(tmp_path, monkeypatch):
    managed(tmp_path, frozen())
    (tmp_path / "reports/experiment.yaml").write_text(
        "schema_version: 2\nharness: /must/not/read.yaml\n"
    )
    with pytest.raises(ValueError, match="complete schema 1"):
        experiment_run._configuration(tmp_path)


@pytest.mark.parametrize(
    "mode,evaluate", [("baseline", False), ("transfer", False), ("evolution", True)]
)
def test_new_v2_action_conflict_is_rejected_before_output_creation(
    tmp_path, monkeypatch, mode, evaluate
):
    from corsi.run import experiment

    monkeypatch.setattr(
        experiment, "validate_experiment", lambda *args, **kwargs: dict(resolved=frozen(mode))
    )
    output = tmp_path / "not-created"
    with pytest.raises(ValueError, match="requires corsi"):
        experiment_run.execute(output, config=tmp_path / "input.yaml", evaluate_only=evaluate)
    assert not output.exists()


def test_resume_action_conflict_is_rejected_without_refreshing_logs(tmp_path, monkeypatch):
    resolved = frozen("evolution")
    managed(tmp_path, resolved)
    before = (tmp_path / "reports/experiment.json").read_bytes()
    with pytest.raises(ValueError, match="requires corsi run"):
        experiment_run.execute(tmp_path, resume=True, evaluate_only=True)
    assert (tmp_path / "reports/experiment.json").read_bytes() == before
    assert not (tmp_path / "logs").exists()


@pytest.mark.parametrize("exported_method", ["opro", None])
def test_unprepared_v2_transfer_resume_rechecks_source_method_before_preparing(
    tmp_path, monkeypatch, exported_method
):
    from corsi.run import experiment

    resolved = frozen("transfer", method="ace")
    managed(tmp_path, resolved)
    # The resumed V2 method must be checked against the actual export again.
    monkeypatch.setattr(
        experiment,
        "validate_experiment",
        lambda *args, **kwargs: dict(
            resolved=dict(schema_version=1, config=resolved["config"]),
            transfer={} if exported_method is None else dict(source_method=exported_method),
            checked_recipe=object(),
        ),
    )
    monkeypatch.setattr(
        experiment_run, "summarize", lambda _: pytest.fail("Invalid source reached preparation")
    )
    original = (tmp_path / "reports/experiment.json").read_bytes()
    with pytest.raises(ValueError, match="Frozen transfer source method differs"):
        experiment_run.execute(tmp_path, resume=True, prepare_only=True, offline=True)
    assert (tmp_path / "reports/experiment.json").read_bytes() == original
    assert not (tmp_path / "input").exists()
    assert not (tmp_path / "logs").exists()
    assert not (tmp_path / ".experiment.lock").exists()


def test_unprepared_v2_transfer_resume_retains_selection_for_a_matching_source(
    tmp_path, monkeypatch
):
    from corsi.run import experiment

    resolved = frozen("transfer", method="ace")
    managed(tmp_path, resolved)
    monkeypatch.setattr(
        experiment,
        "validate_experiment",
        lambda *args, **kwargs: dict(
            resolved=dict(schema_version=1, config=resolved["config"]),
            transfer=dict(source_method="ace"),
            checked_recipe=object(),
        ),
    )
    monkeypatch.setattr(experiment_run, "summarize", lambda _: dict(report_error=False))
    seen = []

    def prepare(root, **kwargs):
        seen.append(kwargs["plan"])
        return root / "input/recipe.yaml"

    monkeypatch.setattr(experiment_run, "_prepare", prepare)
    result, code = experiment_run.execute(tmp_path, resume=True, prepare_only=True, offline=True)
    assert code == 0 and result["model_calls"] == 0
    assert seen[0]["resolved"] == resolved
    assert seen[0]["transfer"]["source_method"] == "ace"


def recipe(method, *, loop=True):
    use = dict(
        gepa="population",
        ace="ace",
        opro="benchmark_opro",
        ahe="benchmark_ahe",
        component="default",
    )[method]
    if method == "component":
        mutate = dict(
            module="corsi.adapters.operators.component_evolution",
            name="ComponentOptimize",
            config=dict(policy=dict(strategy="component_rca")),
        )
    else:
        mutate = dict(
            module="corsi.adapters.operators.native_methods",
            name="MiniAgentHarnessOptimize" if method == "ahe" else "MethodOptimize",
            config={} if method == "ahe" else dict(method=method),
        )
    return dict(
        orchestrator=dict(use=use, operators=dict(optimize=mutate)),
        loop=dict(max_attempts=1 if loop else 0),
    )


def source_metadata(root, method):
    config = dict(
        schema_version=1,
        evolution=dict(strategy="component_rca" if method == "component" else method),
        loop=dict(max_attempts=1),
    )
    payload = json.dumps(config, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    managed(
        root,
        dict(
            schema_version=1, config=config, sha256=hashlib.sha256(payload).hexdigest(), sources=[]
        ),
    )
    return root / "run"


@pytest.mark.parametrize("method", ["gepa", "ace", "opro", "ahe", "component"])
def test_source_method_cross_checks_frozen_strategy_and_archived_wiring(tmp_path, method):
    run = source_metadata(tmp_path / "arbitrary-name", method)
    assert source_method(run, recipe(method), expected=method) == method


def test_transfer_method_cannot_be_inferred_from_directory_or_requested_name(tmp_path):
    run = source_metadata(tmp_path / "ace", "opro")
    with pytest.raises(ValueError, match="differs from the selected method"):
        source_method(run, recipe("opro"), expected="ace")
    with pytest.raises(ValueError, match="disagree"):
        source_method(run, recipe("ace"), expected="ace")


def test_v2_source_method_does_not_reopen_original_fragments(tmp_path):
    root = tmp_path / "directory-name-is-not-the-method"
    managed(root, frozen("evolution", method="ace"))
    assert source_method(root / "run", recipe("ace"), expected="ace") == "ace"


def test_recipe_only_source_needs_unambiguous_algorithm_wiring(tmp_path):
    assert source_method(tmp_path / "run", recipe("opro"), expected="opro") == "opro"
    ambiguous = dict(orchestrator=dict(use="batch", operators={}), loop=dict(max_attempts=2))
    with pytest.raises(ValueError, match="ambiguous"):
        source_method(tmp_path / "run", ambiguous, expected="opro")
    # Old V1 transfer acceptance is unchanged when no explicit method is selected.
    assert source_method(tmp_path / "run", ambiguous) is None
    with pytest.raises(ValueError, match="no evolution attempts"):
        source_method(tmp_path / "run", recipe("opro", loop=False), expected="opro")


def legacy_frozen():
    resolved = frozen()
    resolved["config"]["benchmark"]["counts"] = dict(train=1, gate=1, sealed=1)
    resolved["config"]["evolution"]["observable_components"] = []
    resolved["config"]["orchestrator"] = dict(
        operators=dict(optimize=dict(use="llm_patch"), filter=dict(use="syntax_check"))
    )
    resolved["sha256"] = composition_sha(resolved["config"], resolved["composition"])
    return resolved


def test_legacy_v2_wire_hash_is_verified_before_canonical_read_only_interpretation(
    tmp_path, monkeypatch
):
    from corsi.compatibility import experiment as canonical_experiment
    from corsi.reports.publication import metadata
    from corsi.run.experiment_composition import verify_frozen

    wire = legacy_frozen()
    original = deepcopy(wire)
    view = canonical_experiment(wire["config"])
    assert view["benchmark"]["counts"] == dict(train=1, val=1, test=1)
    assert set(view["orchestrator"]["operators"]) == {"optimize", "filter"}
    assert composition_sha(view, wire["composition"]) != wire["sha256"]
    assert verify_frozen(wire, wire["config"])
    assert verify_frozen(wire, view)
    assert wire == original
    managed(tmp_path, wire)
    before = {p.name: p.read_bytes() for p in (tmp_path / "reports").iterdir()}
    assert experiment_run._configuration(tmp_path) == tmp_path / "reports/experiment.yaml"
    assert metadata(tmp_path, canonical=False)["experiment"] == wire
    assert metadata(tmp_path)["experiment"]["config"] == view
    assert before == {p.name: p.read_bytes() for p in (tmp_path / "reports").iterdir()}


@pytest.mark.parametrize("change", ["wire", "view", "dual_alias"])
def test_legacy_v2_hash_or_interpreted_view_cannot_be_substituted(change):
    from corsi.compatibility import experiment as canonical_experiment
    from corsi.run.experiment_composition import verify_frozen

    wire = legacy_frozen()
    view = canonical_experiment(wire["config"])
    if change == "wire":
        wire["config"]["loop"]["run_seed"] = 43
    elif change == "view":
        view["name"] = "tampered-view"
    else:
        wire["config"]["benchmark"]["counts"]["val"] = 1
        wire["sha256"] = composition_sha(wire["config"], wire["composition"])
        view = wire["config"]
    with pytest.raises(ValueError, match="Frozen|Conflicting old and new names"):
        verify_frozen(wire, view)
