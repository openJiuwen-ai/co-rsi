# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Exercise the recorded history and import through the public CLI."""

import json
import os
import sys

import pytest
import yaml

from corsi.substrate.configuration import fields
from tests.unit_tests.cli.commands import checked, contents
from tests.unit_tests.library.algorithms.gepa.gepa_scoring import gepa_config as gepa_config
from tests.support.recipe_components import Benchmark, Target


@pytest.mark.usefixtures("direct_evaluation")
def test_multi_candidate_checkpoint_and_candidate_branch(recipe_config, tmp_path):
    recipe_config["loop"]["max_attempts"] = 2
    recipe_config["orchestrator"]["use"] = "multi_candidate"
    recipe_config["orchestrator"]["config"] = {"candidate_count": 2}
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
    # One round is enough to observe a fresh candidate branch starting at round one.
    limits = tmp_path / "candidate-limits.yaml"
    limits.write_text(yaml.safe_dump({"loop": {"max_attempts": 1}}))
    candidate = checked(
        "checkpoint", "create", *common, "--node-id", root["node_id"],
        "--snapshot-id", root["snapshot_id"], "--output", fresh, "--override", limits,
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
        facts = [
            json.loads(line)["event"]
            for line in (directory / "archive.jsonl").read_text().splitlines()
        ]
        started = [f["attempt_id"] for f in facts if f["kind"] == "attempt_started"]
        assert started[0] == f"attempt-{first}-candidate-0"
        if directory == continued:
            assert checked("run", "--resume", "--output", continued, "--format", "json") == finished
    assert selected_input(continued) == natural








@pytest.mark.usefixtures("local_component_checks")
def test_multi_candidate_overrides_candidate_count_and_regrades_only_inherited_pool(
    recipe_config, tmp_path
):
    from corsi.checkpoint import branch, catalog
    from corsi.kernel.assembly import create_run, resume_run
    from corsi.kernel.recipe import normalize_recipe

    flow = recipe_config["orchestrator"]
    flow["use"], flow["config"] = "multi_candidate", {"candidate_count": 4}
    flow["operators"]["optimize"] = {
        "module": "tests.support.workspace_edit",
        "name": "WorkspaceEdit",
    }
    source = tmp_path / "source"
    with create_run(normalize_recipe(recipe_config, base_dir=tmp_path), run_dir=source) as run:
        run.run()
    history = catalog.history(source)
    point = dict(source_run_id=history["source_run_id"], checkpoint_id="round:1")
    output = tmp_path / "override"
    overrides = dict(
        orchestrator=dict(config=dict(candidate_count=8)),
        loop=dict(max_attempts=2),
        evaluation=dict(benchmark=dict(module=__name__, name="AlternateBenchmark",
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
        assert all(
            event["conditions"]["grader_id"] == "recipe-test-alternate-grader"
            for event in observations
        )
        val = [event for event in observations if event["purpose"] == "val"]
        assert len(val) == len(preview["reevaluate"])
        assert (
            run._kernel.journal.get("branch:import")["previous_scores"]
            == preview["previous_scores"]
        )


@pytest.mark.usefixtures("local_component_checks")
def test_multi_candidate_uses_current_consumer_conditions_after_same_binding_upgrade(
    recipe_config, tmp_path, monkeypatch
):
    from corsi.checkpoint import branch, catalog
    from corsi.kernel.assembly import create_run, resume_run
    from corsi.kernel.recipe import normalize_recipe
    from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder

    monkeypatch.delenv("CORSI_TEST_GRADER_REVISION", raising=False)
    recipe_config["evaluation"]["benchmark"].update(module=__name__, name="VersionedBenchmark")
    recipe_config["target"]["adapter"].update(module=__name__, name="VersionedTarget")
    flow = recipe_config["orchestrator"]
    flow["use"], flow["config"] = "multi_candidate", {"candidate_count": 2}
    flow["operators"]["optimize"] = {
        "module": "tests.support.workspace_edit", "name": "WorkspaceEdit",
    }
    flow["operators"]["filter"] = {"module": __name__, "name": "AllowRepeatedSnapshots"}
    source = tmp_path / "source"
    with create_run(normalize_recipe(recipe_config, base_dir=tmp_path), run_dir=source) as run:
        run.run()
    listed = catalog.history(source)
    first = [node for node in listed["candidates"] if node["round"] == 1]
    assert [node["slot"] for node in first] == [0, 1]
    assert first[0]["snapshot_id"] == first[1]["snapshot_id"]
    assert first[0]["node_id"] != first[1]["node_id"]
    assert all(node["scores"].get("val") == {"score": 1} for node in first), [
        (node["slot"], node["status"], node["scores"]) for node in first
    ]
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
                assert all(
                    event["conditions"]["grader_id"].endswith("-new-protocol") == rebuild
                    for event in events
                )
                for event in validation:
                    report = EvaluationRecorder(run._kernel.archive).load(event["evaluation_id"])[
                        -1
                    ]["report"]
                    assert report["conditions"].get("require_all_attempted", False) == (
                        revision == "changed-target"
                    )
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

    components = __name__
    recipe_config["target"]["adapter"] = dict(module=components, name="TreeScoreTarget")
    recipe_config["loop"].update(
        max_attempts=2, concurrency=dict(max_operator_calls=2, max_active_workers=2)
    )
    flow = recipe_config["orchestrator"]
    flow.update(use="tree_exploration", config=dict(parents_per_round=2, optimization_workers=2))
    flow["operators"].update(
        select=dict(
            use="batch_function_selector",
            config=dict(
                count=2,
                function=dict(
                    module="library.common.operators.select.quality_exploration",
                    name="select_parents",
                ),
            ),
        ),
        rollout=dict(
            use="cached_failure_sampler",
            config=dict(
                sample_size=1,
                exploration_fraction=0.0,
                success_threshold=2.0,
            ),
        ),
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
        assert attempts and all(
            row["event"]["attempt_id"].startswith("attempt-1-") for row in attempts
        )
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


class AlternateBenchmark(Benchmark):
    grader_id = "recipe-test-alternate-grader"




class VersionedBenchmark(Benchmark):
    def __init__(self):
        import os

        self.revision = os.environ.get("CORSI_TEST_GRADER_REVISION")
        if self.revision == "changed-conditions":
            self.grader_id += "-new-protocol"

    def grade(self, task, output, *, timeout):
        if self.revision == "compatible-upgrade":
            return dict(scores={"score": float(output["payload"])}, artifacts=[])
        return super().grade(task, output, timeout=timeout)

    @classmethod
    def prepare(cls, config, context):
        prepared = super().prepare(config, context)
        prepared["conditions"]["grader_id"] = cls().grader_id
        return prepared

    @classmethod
    def create(cls, prepared, context):
        instance = super().create(prepared, context)
        if instance.grader_id != prepared["conditions"]["grader_id"]:
            raise ValueError("Grader no longer consumes these prepared resources")
        return instance



class VersionedTarget(Target):
    @property
    def allow_failure_scores(self):
        import os

        return os.environ.get("CORSI_TEST_GRADER_REVISION") == "changed-target"



class TreeScoreTarget(Target):
    def execute(self, snapshot_id, task, *, timeout):
        import re

        from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore

        snapshots = SnapshotStore(self.runtime["directory"], FileRules(lambda _: True, "tree-test"))
        solver = snapshots.load(snapshot_id).files["solver.py"]
        score = int(re.search(rb"return (\d+)", solver).group(1))
        return dict(status="completed", output=score, elapsed=0.01)



class TreeJointDiagnosis:
    joint_parents = True
    provided_plan_formats = ("joint-diagnosis-v1",)

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    def diagnose(self, parent, rollout, ctx):
        from corsi.contracts.models import DiagnosisReport

        comparison = "Compare each parent's public Train report"
        directions = [
            dict(
                branch_slot=row["branch_slot"], parent_snapshot_id=row["parent"],
                direction=f"Explore slot {row['branch_slot']}",
                rationale="Different solver alternatives", verification_plan="Score solver",
            )
            for row in ctx.inputs["joint_branches"]
        ]
        return DiagnosisReport(parent.snapshot_id, comparison, plan=json.dumps(
            dict(format="joint-diagnosis-v1", comparison=comparison, directions=directions),
        ))



class TreeSlotEdit:
    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    def optimize(self, candidate, diagnosis, ctx):
        if ctx.call_id == "attempt-0-branch-0":
            candidate.write_bytes("solver.py", b"def solve():\n    return 2\n")


class AllowRepeatedSnapshots:
    retry_safe = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    def check(self, parent, candidate, diff, rollout, ctx):
        from library.common.operators.filter.resource_guard import check_syntax

        return check_syntax(parent, candidate, diff, required_entries={"solver.py": True})
