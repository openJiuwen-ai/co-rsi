# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Exercise the recorded history and import through the public CLI."""

import json
import os

import pytest
import yaml

from tests.integration.cli.test_cli import checked, contents
from tests.integration.pipelines.test_gepa_search import gepa_config as gepa_config


@pytest.mark.usefixtures("local_component_checks")
def test_batch_checkpoint_and_candidate_branch(recipe_config, tmp_path):
    recipe_config["loop"]["max_attempts"] = 2
    recipe_config["orchestrator"]["use"] = "batch"
    recipe_config["orchestrator"]["config"] = {"candidate_count": 2}
    recipe_config["orchestrator"]["operators"]["score"] = {"use": "full_train_batch_scorer"}
    recipe = tmp_path / "recipe.yaml"
    recipe.write_text(yaml.safe_dump(recipe_config))
    source = tmp_path / "source"
    result = checked("run", "--recipe", recipe, "--output", source, "--format", "json")
    catalog = checked("checkpoint", "list", "--source", source, entry="module")
    run_id = catalog["source_run_id"]
    assert result["run_id"] == run_id
    assert [row["completed_round"] for row in catalog["checkpoints"]] == [1, 2]
    assert len(catalog["candidates"]) == 5
    before = contents(source)
    common = ("--source", source, "--source-run-id", run_id)
    point = ("--checkpoint-id", "round:1")
    continued = tmp_path / "continued"
    preview = checked("checkpoint", "preview", *common, *point)
    branch = checked("checkpoint", "create", *common, *point, "--output", continued)
    assert {key: branch[key] for key in preview} == preview
    assert branch["start_round"] == 2

    from corsi.checkpoint.catalog import committed, open_source
    from corsi.kernel.execution.supervisor import decode

    def selected_input(directory):
        archive, _, _ = open_source(directory)
        choice = decode(committed(archive, "call:attempt-1-candidate-0:select:identity")["input"])
        rollout = decode(committed(archive, "call:attempt-1-candidate-0:rollout:identity")["input"])
        return choice["versions"], choice["history"], choice["ctx"].config["seed"], rollout["tasks"]

    natural = selected_input(source)
    root = next(row for row in catalog["candidates"] if row["node_id"] == "attempt-0-candidate-1")
    fresh = tmp_path / "fresh"
    candidate = checked(
        "checkpoint", "create", *common, "--node-id", root["node_id"],
        "--snapshot-id", root["snapshot_id"], "--output", fresh,
    )
    assert candidate["start_round"] == 1
    assert candidate["branched_from"]["snapshot_id"] == root["snapshot_id"]
    assert len({run_id, branch["run_id"], candidate["run_id"]}) == 3
    alternate = checked(
        "checkpoint", "preview", *common, "--node-id", root["node_id"],
        "--snapshot-id", "not-the-selected-snapshot", code=2,
    )
    assert alternate["checks"][-1]["reason"] == "Selected node does not own the specified snapshot"
    assert contents(source) == before
    source.rename(tmp_path / "moved")
    for directory, expected, first in ((continued, branch, 1), (fresh, candidate, 0)):
        finished = checked("run", "--resume", "--output", directory, "--format", "json")
        assert finished["run_id"] == expected["run_id"]
        facts = [json.loads(line)["event"] for line in (directory / "archive.jsonl").read_text().splitlines()]
        started = [f["attempt_id"] for f in facts if f["kind"] == "attempt_started"]
        assert started[0] == f"attempt-{first}-candidate-0"
        assert checked("run", "--resume", "--output", directory, "--format", "json") == finished
    assert selected_input(continued) == natural


@pytest.mark.usefixtures("local_component_checks")
def test_checkpoint_commit_window_and_destination_conflict(recipe_config, tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    from corsi.checkpoint import branch, catalog
    from corsi.kernel.assembly import create_run, resume_run
    from corsi.kernel.recipe import normalize_recipe

    source = tmp_path / "source"
    destination = tmp_path / "destination"
    recipe_config["orchestrator"]["operators"]["optimize"] = {
        "module": "tests.support.recipe_components", "name": "WorkspaceEdit",
    }
    recipe = normalize_recipe(recipe_config, base_dir=tmp_path)
    with create_run(recipe, run_dir=source) as run:
        def interrupt(label):
            if label == "checkpoint:before-commit":
                raise InterruptedError("checkpoint artifact saved")

        run._kernel.checkpoint = interrupt
        with pytest.raises(InterruptedError, match="checkpoint artifact saved"):
            run.run()
        assert not catalog.history(source)["checkpoints"]
        frozen = (source / "checkpoints/round-1.json").read_bytes()

    with resume_run(source) as run:
        result = run.run()
        assert len(run._kernel.archive.query(kind="checkpoint_committed")) == 1
        from corsi.checkpoint.state import publish

        with pytest.raises(ValueError, match="Checkpoint content conflict"):
            publish(run._kernel, "default", 0, {"unexpected": True}, [run.root_id])
    assert (source / "checkpoints/round-1.json").read_bytes() == frozen
    selection = dict(source_run_id=result["run_id"], checkpoint_id="round:1")
    before = contents(source)
    with pytest.raises(InterruptedError, match="import cancelled"):
        branch.create(source, destination, selection=selection, cancelled=lambda: True)
    assert not destination.exists()

    def create():
        try:
            return branch.create(source, destination, selection=selection)["run_id"]
        except FileExistsError:
            return None

    with ThreadPoolExecutor(max_workers=2) as workers:
        outcomes = list(workers.map(lambda _: create(), range(2)))
    assert sum(value is not None for value in outcomes) == 1
    assert contents(source) == before
    assert not list(tmp_path.glob(".checkpoint-*"))
    converted = tmp_path / "converted"
    branch.create(
        source, converted, selection=selection,
        overrides=dict(
            loop=dict(max_attempts=2),
            orchestrator=dict(
                use="batch", operators=dict(score=dict(use="full_train_batch_scorer")),
            ),
        ),
    )
    with resume_run(converted) as run:
        run.run()
        started = run._kernel.archive.query(kind="attempt_started")
        assert [row["event"]["attempt_id"] for row in started] == ["attempt-1-candidate-0"]
    snapshot = next(path for path in (source / "snapshots").glob("*.json"))
    snapshot.write_bytes(snapshot.read_bytes() + b"corrupted")
    from corsi.substrate.storage.archive import EventValidationError

    with pytest.raises(EventValidationError):
        branch.create(source, tmp_path / "corrupt", selection=selection)
    assert not (tmp_path / "corrupt").exists()


@pytest.mark.usefixtures("local_component_checks")
@pytest.mark.skipif(
    os.environ.get("CORSI_TEST_LONG_CHECKPOINT") != "1",
    reason="opt-in 80-round managed storage measurement",
)
def test_storage_is_bound_to_selected_round(recipe_config, tmp_path):
    from corsi.checkpoint import branch, catalog
    from corsi.kernel.assembly import create_run, resume_run
    from corsi.kernel.recipe import normalize_recipe

    source = tmp_path / "long-run"
    recipe_config["loop"].update(max_attempts=80, total_timeout=None)
    recipe_config["orchestrator"]["operators"]["optimize"] = {
        "module": "tests.support.recipe_components", "name": "WorkspaceEdit",
    }
    (tmp_path / "seed/solver.py").write_text("def solve():\n    return 3\n")
    with create_run(normalize_recipe(recipe_config, base_dir=tmp_path), run_dir=source) as run:
        def interrupt(label):
            if label == "checkpoint:before-commit" and run._kernel.archive.get("checkpoint:round:8"):
                raise InterruptedError("after eight committed rounds")

        run._kernel.checkpoint = interrupt
        with pytest.raises(InterruptedError, match="eight committed rounds"):
            run.run()
        run_id = run._kernel.archive.run_id
    early = catalog.history(source)
    assert len(early["checkpoints"]) == 8
    assert early["candidates"][3]["status"] == "no_change"
    assert early["candidates"][3]["snapshot_id"] == early["candidates"][0]["snapshot_id"]
    select = dict(source_run_id=run_id, checkpoint_id="round:3")
    eight = branch.create(source, tmp_path / "branch-eight", selection=select)

    with resume_run(source) as run:
        assert run.run()["run_id"] == run_id
    assert len(catalog.history(source)["checkpoints"]) == 80
    eighty = branch.create(source, tmp_path / "branch-eighty", selection=select)
    assert eighty["estimated_copy_bytes"] == eight["estimated_copy_bytes"]
    assert eighty["snapshots"] == eight["snapshots"]
    assert eighty["artifacts"] == eight["artifacts"]
    assert eighty["source_bytes"]["executions"] > eight["source_bytes"]["executions"]
    # Only the output directory spelling can affect initial metadata.
    assert abs(eighty["initial_bytes"] - eight["initial_bytes"]) < 32
    for measurement in (eight, eighty):
        print(json.dumps({key: measurement[key] for key in (
            "source_bytes", "estimated_copy_bytes", "initial_bytes", "initial_bytes_by_category"
        )}, sort_keys=True))


@pytest.mark.usefixtures("local_component_checks")
@pytest.mark.parametrize("method", ["population", "ace", "rrsi"])
def test_method_branch_matches_natural_continuation(method, request, tmp_path):
    from corsi.checkpoint import branch, catalog
    from corsi.kernel.assembly import create_run, resume_run
    from corsi.kernel.recipe import normalize_recipe

    if method == "population":
        config = request.getfixturevalue("gepa_config")
    elif method == "ace":
        from tests.integration.pipelines.test_ace_search import ace_recipe

        config = ace_recipe(request.getfixturevalue("recipe_config"), tmp_path, "online")
    else:
        from tests.support.rrsi import recipe

        config = recipe(tmp_path)
    source = tmp_path / "natural"
    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=source) as run:
        original = run.run()
    history = catalog.history(source)
    assert len(history["checkpoints"]) >= 2
    selection = dict(source_run_id=history["source_run_id"], checkpoint_id="round:1")
    output = tmp_path / "continuation"
    overrides = None
    if method in ("population", "ace"):
        # These model substitutes advance a response script through their own log.
        # Position a separate script log at the same response before comparison.
        script = (tmp_path / "model.jsonl").read_text().splitlines()
        previous = 2 if method == "population" else 3
        branch_log = tmp_path / "branch-model.jsonl"
        branch_log.write_text("\n".join(script[:previous]) + "\n")
        overrides = {"worker": {"client": {"config": {"log": str(branch_log)}}}}
    branch.create(source, output, selection=selection, overrides=overrides)
    source.rename(tmp_path / "offline-source")

    with resume_run(output) as run:
        result = run.run()
        assert result["selected_version"] == original["selected_version"]
        events = run._kernel.archive.query(kind="attempt_started")
        index = 2 if method == "rrsi" else 1
        assert events[0]["event"]["attempt_id"].split("-")[1] == str(index)
        if method == "population":
            assert result["metric_calls"] == original["metric_calls"]
            assert result["population"] == original["population"]
        if method == "ace":
            assert result["online_tasks"] == original["online_tasks"]
            assert result["online_score"] == original["online_score"]
        if method == "rrsi":
            assert result["search"]["trajectory"] == original["search"]["trajectory"]


@pytest.mark.usefixtures("local_component_checks")
def test_batch_overrides_candidate_count_and_regrades_only_inherited_pool(recipe_config, tmp_path):
    from corsi.checkpoint import branch, catalog
    from corsi.kernel.assembly import create_run, resume_run
    from corsi.kernel.recipe import normalize_recipe

    flow = recipe_config["orchestrator"]
    flow["use"], flow["config"] = "batch", {"candidate_count": 4}
    flow["operators"]["score"] = {"use": "full_train_batch_scorer"}
    flow["operators"]["optimize"] = {"module": "tests.support.recipe_components", "name": "WorkspaceEdit"}
    source = tmp_path / "source"
    with create_run(normalize_recipe(recipe_config, base_dir=tmp_path), run_dir=source) as run:
        run.run()
    history = catalog.history(source)
    point = dict(source_run_id=history["source_run_id"], checkpoint_id="round:1")
    output = tmp_path / "override"
    overrides = dict(
        orchestrator=dict(config=dict(candidate_count=8)),
        loop=dict(max_attempts=2),
        evaluation=dict(benchmark=dict(module="tests.support.recipe_components", name="AlternateBenchmark",
                                  config=dict(log=str(tmp_path / "new-prepare.log")))),
    )
    preview = branch.preview(source, selection=point, overrides=overrides)
    assert preview["rebuild"] == ["benchmark"]
    assert preview["previous_scores"]
    branch.create(source, output, selection=point, overrides=overrides)
    source.rename(tmp_path / "moved")
    with resume_run(output) as run:
        run.run()
        archive = run._kernel.archive
        starts = [row["event"]["attempt_id"] for row in archive.query(kind="attempt_started")]
        assert starts == [f"attempt-1-candidate-{slot}" for slot in range(8)]
        observations = [row["event"] for row in archive.query(kind="evaluation_recorded")]
        assert all(event["conditions"]["grader_id"] == "recipe-test-alternate-grader" for event in observations)
        val = [event for event in observations if event["purpose"] == "val"]
        assert len(val) == len(preview["reevaluate"])
        assert run._kernel.journal.get("branch:import")["previous_scores"] == preview["previous_scores"]


@pytest.mark.usefixtures("local_component_checks")
def test_batch_uses_current_consumer_conditions_after_same_binding_upgrade(recipe_config, tmp_path, monkeypatch):
    from corsi.checkpoint import branch, catalog
    from corsi.kernel.assembly import create_run, resume_run
    from corsi.kernel.recipe import normalize_recipe
    from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder

    monkeypatch.delenv("CORSI_TEST_GRADER_REVISION", raising=False)
    recipe_config["evaluation"]["benchmark"]["name"] = "VersionedBenchmark"
    recipe_config["target"]["adapter"]["name"] = "VersionedTarget"
    flow = recipe_config["orchestrator"]
    flow["use"], flow["config"] = "batch", {"candidate_count": 2}
    flow["operators"]["score"] = {"use": "full_train_batch_scorer"}
    flow["operators"]["optimize"] = {
        "module": "tests.support.recipe_components", "name": "WorkspaceEdit",
    }
    source = tmp_path / "source"
    with create_run(normalize_recipe(recipe_config, base_dir=tmp_path), run_dir=source) as run:
        run.run()
    listed = catalog.history(source)
    first = [node for node in listed["candidates"] if node["round"] == 1]
    assert [node["slot"] for node in first] == [0, 1]
    assert first[0]["snapshot_id"] == first[1]["snapshot_id"]
    assert first[0]["node_id"] != first[1]["node_id"]
    assert all(node["scores"]["val"] == {"score": 1} for node in first)
    point = dict(source_run_id=listed["source_run_id"], checkpoint_id="round:1")
    overrides = {"loop": {"max_attempts": 2}}
    for revision in ("compatible-upgrade", "changed-target", "changed-conditions"):
        monkeypatch.setenv("CORSI_TEST_GRADER_REVISION", revision)
        output = tmp_path / revision
        preview = branch.preview(source, selection=point, overrides=overrides)
        branch.create(source, output, selection=point, overrides=overrides)
        changed = revision != "compatible-upgrade"
        rebuild = revision == "changed-conditions"
        assert preview["rebuild"] == (["benchmark"] if rebuild else [])
        assert bool(preview["previous_scores"]) == changed
        assert bool(preview["inherit"]["evaluations"]) != changed
        if not changed:
            monkeypatch.setenv("CORSI_TEST_GRADER_REVISION", "changed-target")
            with pytest.raises(ValueError, match="Imported evaluation conditions changed"):
                with resume_run(output):
                    pytest.fail("Changed conditions reached the runner")
            assert not list((output / "executions").iterdir())
            monkeypatch.setenv("CORSI_TEST_GRADER_REVISION", revision)
        with resume_run(output) as run:
            run.run()
            events = [row["event"] for row in run._kernel.archive.query(kind="evaluation_recorded")]
            validation = [event for event in events if event["purpose"] == "val"]
            if changed:
                assert all(event["conditions"]["grader_id"].endswith("-new-protocol") == rebuild for event in events)
                for event in validation:
                    report = EvaluationRecorder(run._kernel.archive).load(event["evaluation_id"])[-1]["report"]
                    assert report["conditions"].get("require_all_attempted", False) == (revision == "changed-target")
                assert len(validation) == len(preview["reevaluate"]) == 2
                assert not any(event["metadata"].get("imported_from") for event in events)
            else:
                assert all(event["metadata"].get("imported_from") for event in validation)
                assert preview["reevaluate"] == []
        assert len((tmp_path / "prepare.log").read_text().splitlines()) == (2 if rebuild else 1)


@pytest.mark.usefixtures("local_component_checks")
def test_tree_checkpoint_preserves_frontier_lineage_and_next_round(recipe_config, tmp_path):
    from corsi.checkpoint import branch, catalog
    from corsi.kernel.assembly import create_run, resume_run
    from corsi.kernel.execution.supervisor import decode
    from corsi.kernel.recipe import normalize_recipe

    components = "tests.support.recipe_components"
    recipe_config["target"]["adapter"] = dict(module=components, name="TreeScoreTarget")
    recipe_config["loop"].update(max_attempts=2, concurrency=dict(max_operator_calls=2, max_active_workers=2))
    flow = recipe_config["orchestrator"]
    flow.update(use="tree_exploration", config=dict(parents_per_round=2, optimization_workers=2))
    flow["operators"].update(
        select=dict(use="batch_function_selector", config=dict(
            count=2, function=dict(module="library.operators.select.quality_exploration", name="select_parents"),
        )),
        rollout=dict(use="cached_failure_sampler", config=dict(
            sample_size=1, exploration_fraction=0.0, success_threshold=2.0,
        )),
        diagnose=dict(module=components, name="TreeJointDiagnosis"),
        optimize=dict(module=components, name="TreeSlotEdit"),
    )
    source = tmp_path / "natural-tree"
    def interrupt(label):
        if label == "evolution:round-committed":
            raise RuntimeError("after formal tree commit")

    with create_run(normalize_recipe(recipe_config, base_dir=tmp_path), run_dir=source) as run:
        run._kernel.checkpoint = interrupt
        with pytest.raises(RuntimeError, match="after formal tree commit"):
            run.run()
    assert not catalog.history(source)["checkpoints"]

    with resume_run(source) as run:
        natural = run.run()
        assert natural["reason"] == "attempt_limit", natural
        journal = run._kernel.journal
        plan = journal.get("round-1:plan")
        parents = decode(journal.get("attempt-1-selection:select")["value"])
        rollouts = {
            slot: decode(journal.get(f"attempt-1-branch-{slot}:rollout")["value"])
            for slot in range(2)
        }
        root = run.root_id
    best = natural["selected_version"]
    assert plan["versions"] == [root, best]
    assert best != root
    assert parents.parent_ids == (best, root)
    assert any(node["status"] == "no_change" for node in plan["tree"]["nodes"])
    assert rollouts[1].reuse_result_id.startswith("attempt-0-branch-")

    history = checked("checkpoint", "list", "--source", source)
    output = tmp_path / "tree-round-branch"
    created = checked(
        "checkpoint", "create", "--source", source, "--source-run-id", natural["run_id"],
        "--checkpoint-id", "round:1", "--output", output,
    )
    assert created["start_round"] == 2
    assert set(created["snapshots"]) == {root, best}
    with pytest.raises(ValueError, match="scoring-dependent state"):
        branch.preview(
            source, selection=dict(source_run_id=natural["run_id"], checkpoint_id="round:1"),
            overrides={"evaluation": {"repetitions": 2}},
        )
    candidate = next(item for item in history["candidates"] if item["snapshot_id"] == best)
    single = tmp_path / "tree-candidate-branch"
    branch.create(source, single, selection={
        key: candidate[key] for key in ("source_run_id", "node_id", "snapshot_id")
    }, overrides={"loop": {"max_attempts": 1}})
    source.rename(tmp_path / "offline-tree-source")
    (tmp_path / "seed/solver.py").unlink()

    with resume_run(output) as run:
        continued = run.run()
        journal = run._kernel.journal
        assert continued["selected_version"] == best
        assert journal.get("round-1:plan") == plan
        assert decode(journal.get("attempt-1-selection:select")["value"]) == parents
        for slot, rollout in rollouts.items():
            assert decode(journal.get(f"attempt-1-branch-{slot}:rollout")["value"]) == rollout
        attempts = run._kernel.archive.query(kind="attempt_started")
        assert attempts and all(row["event"]["attempt_id"].startswith("attempt-1-") for row in attempts)
        assert all(
            row["event"]["metadata"].get("imported_from")
            for row in run._kernel.archive.query(kind="evaluation_recorded")
            if row["event"]["evaluation_id"].startswith(("baseline", "attempt-0-"))
        )
    with resume_run(single) as run:
        # Candidate branches get a new root with the same content and no inherited parent.
        new_root = run._kernel.snapshots.load(run.root_id)
        assert new_root.files["solver.py"].content == b"def solve():\n    return 2\n"
        assert new_root.parent_id is None
        run.run()
        assert run._kernel.journal.get("round-0:plan")["versions"] == [run.root_id]
