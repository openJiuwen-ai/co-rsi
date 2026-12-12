# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Consolidated archived transfer resource preparation and archived target identity contracts."""

import hashlib
import json
from copy import deepcopy

import pytest
import yaml

from corsi.adapters.shared.harness_options import normalize_native
from corsi.contracts.models import FileState
from corsi.kernel.recipe import normalize_recipe
from corsi.kernel.state.journal import Journal
from corsi.run.experiment import load_experiment, plan_experiment, prepare_experiment
from corsi.run.harness import target_configuration
from corsi.run.resource_transfer import selected_resources
from corsi.run.run_format import publish
from corsi.substrate.storage.archive import Archive
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot
from corsi.views.comparison import transfer_inputs
from tests.support.paths import PROJECT
from tests.unit_tests.agents.jiuwenswarm.planning_fixtures import _native
from tests.unit_tests.run.experiment_configurations import entry, write_config, write_single_config
from tests.unit_tests.run.synthetic_benchmark_plan import install_synthetic_benchmark

PROMPT = "prompts/alternate.md"
ROOT = PROJECT / "experiments"


def test_prepare_inputs_from_committed_selection(tmp_path, monkeypatch, local_component_checks):
    install_synthetic_benchmark(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "offline-fixture")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.invalid/v1")
    monkeypatch.setenv("MODEL_NAME", "offline")
    options = dict(benchmark=dict(config=dict(counts=dict(train=2, val=1, test=1))))
    baseline_config = write_config(tmp_path / "baseline.yaml", method="gepa", mode="baseline", overrides=options)
    baseline = prepare_experiment(baseline_config, tmp_path / "baseline", offline=True)
    source = baseline.parent / "source"
    files = {
        path.relative_to(source).as_posix(): FileState(path.read_bytes(), executable=bool(path.stat().st_mode & 0o111))
        for path in source.rglob("*")
        if path.is_file()
    }
    changes = {
        PROMPT: FileState(b"Follow the selected instruction.\n", executable=True),
        "skills/main/SKILL.md": FileState(b"Use the selected skill.\n"),
        "agent.yaml": FileState(files["agent.yaml"].content.replace(b"prompts/system.md", PROMPT.encode())),
    }
    resources = ["prompt", "skill", "config"]
    assert all(files.get(name) != state for name, state in changes.items())
    run = tmp_path / "source-run"
    store = SnapshotStore(run, FileRules(lambda _: True, "resource export"))
    root = store.save(build_snapshot(files))
    selected = store.save(build_snapshot({**files, **changes}, parent=root))
    # The newest snapshot is not necessarily the committed selection.
    store.save(build_snapshot(dict(files, **{PROMPT: FileState(b"Unselected\n")}), parent=selected))
    archive = Archive(run, "source-run", snapshots={"source-run": store})
    journal = Journal(archive)
    original = normalize_recipe(yaml.safe_load(baseline.read_bytes()), base_dir=baseline.parent).config
    publish(run)
    journal.put(
        "recipe:identity",
        dict(
            run_id="source-run",
            implementations={},
            config=dict(
                original,
                loop=dict(original["loop"], max_attempts=1),
                orchestrator=dict(
                    use="population",
                    operators=dict(
                        optimize=dict(
                            module="library.algorithms.gepa.operators.optimize.gepa_instruction_mutator",
                            name="GEPAInstructionMutator",
                        )
                    ),
                ),
            ),
        ),
    )
    journal.put("recipe:root", dict(root_id=root.snapshot_id))
    journal.put("run:finished", dict(reason="attempt_limit", selected_version=selected.snapshot_id))

    with pytest.raises(ValueError, match="omits evolved resources"):
        selected_resources(run, ["prompt"])
    provenance, exported, initial = selected_resources(run, resources, expected_method="gepa")
    expected = dict(
        source_run_id="source-run",
        source_run=str(run.resolve()),
        root_id=root.snapshot_id,
        selected_version=selected.snapshot_id,
        source_method="gepa",
        resources=resources,
        files={
            name: dict(sha256=hashlib.sha256(state.content).hexdigest(), executable=state.executable)
            for name, state in exported.items()
        },
        removed=[],
    )
    assert {key: provenance[key] for key in expected} == expected
    assert {name: exported[name] for name in changes} == changes
    assert set(exported) == {name for name in files if name.startswith(("skills/", "prompts/"))} | {
        "agent.yaml",
        "skills/main/SKILL.md",
        PROMPT,
    }
    assert initial == files

    transfer_config = tmp_path / "evaluation.yaml"
    authored = entry(method="gepa", mode="transfer")
    authored.update(transfer_from=str(run), transfer_resources=resources, overrides=options)
    config = write_single_config(transfer_config, authored)
    assert config["mode"] == "transfer" and config["transfer_method"] == "gepa"
    transfer_config.write_text(yaml.safe_dump(dict(config, transfer_method="ace")))
    with pytest.raises(ValueError, match="Transfer source method differs"):
        plan_experiment(transfer_config, tmp_path / "evaluation", operation="prepare")
    assert not (tmp_path / "evaluation").exists()
    transfer_config.write_text(yaml.safe_dump(config))
    candidate = tmp_path / "evaluation"
    prepared = prepare_experiment(transfer_config, candidate / "input", offline=True)
    assert json.loads((prepared.parent / "transfer-provenance.json").read_bytes()) == provenance
    for name, state in {**files, **changes}.items():
        path = prepared.parent / "source" / name
        assert path.read_bytes() == state.content
        assert bool(path.stat().st_mode & 0o111) == state.executable
    recipe = yaml.safe_load(prepared.read_bytes())
    assert recipe["worker"] is None
    assert recipe["orchestrator"] == dict(use="evaluation", config={}, operators={})
    for split in ("train", "val", "test"):
        path = f"dataset/{split}.jsonl"
        assert (prepared.parent / path).read_bytes() == (baseline.parent / path).read_bytes()

    # The report reader derives proof from the committed snapshot and actual inputs.
    resolved = load_experiment(transfer_config)["config"]
    proof, original, directory = transfer_inputs(candidate, resolved, source_run=run)
    assert proof == provenance and directory == run.resolve()
    assert set(original) == set(files)


@pytest.mark.parametrize("changed", [None, "max_calls"])
def test_archived_target_must_match_complete_target_after_metadata_resolution(tmp_path, monkeypatch, changed):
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
    expected = normalize_native(target_configuration("jiuwenswarm", native, baseline["agent"]["target"]), ROOT)
    source = deepcopy(expected)
    if changed:
        source[changed] = expected["max_calls"] + 1

    def selected(directory, requested, *, expected_method):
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

    monkeypatch.setattr("corsi.agents.jiuwenswarm.environment.load_environment", lambda _dir: metadata)
    monkeypatch.setattr("corsi.run.resource_transfer.selected_resources", selected)
    path = tmp_path / "transfer.yaml"
    write_config(
        path,
        benchmark="nq",
        mode="baseline",
        harness="jiuwenswarm",
        dataset="sampled",
        overrides=dict(
            transfer_from=str(tmp_path / "source-run"),
            transfer_resources=["prompt"],
            transfer_method="component",
        ),
    )
    if changed:
        with pytest.raises(ValueError, match="identical Task"):
            plan_experiment(path, tmp_path / "not-created")
    else:
        plan = plan_experiment(path, tmp_path / "not-created")
        assert normalize_native(plan["recipe"]["target"]["adapter"]["config"], ROOT) == expected
