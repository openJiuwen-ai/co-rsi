# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Historical SWE-bench references verify committed evidence without resuming."""

from hashlib import sha256

import pytest

from adapters.benchmarks.swebench.official import EVALUATOR_VERSION
from corsi.contracts.models import FileState
from corsi.kernel.state.journal import Journal
from corsi.run.run_format import FORMAT_FILE, validate
from corsi.substrate.storage.archive import Archive, ArchiveError
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot
from corsi.views.swebench_reference import read_evaluation, read_historical_parent, read_reference


def _archived_reference(directory, *, evaluation_id, split, backend, named_patch=False):
    run = directory / "run"
    store = SnapshotStore(run, FileRules(lambda _: True, "fixture"))
    snapshot = store.save(build_snapshot({"solver.py": FileState(b"pass\n")}))
    archive = Archive(run, "old-run", snapshots={"old-run": store})
    snapshot_id = snapshot.snapshot_id
    journal = Journal(archive)
    journal.put(
        "recipe:identity",
        dict(
            run_id=archive.run_id,
            implementations={},
            config=dict(schema_version=1, orchestrator={}),
        ),
    )
    journal.put("recipe:root", dict(root_id=snapshot_id))
    journal.put("recipe:benchmark", dict(schema_version=1))
    archive.write_json_artifact(
        FORMAT_FILE,
        dict(
            schema_version=1,
            record_format="recipe-v1-orchestrator",
            framework_version="0.0.1",
        ),
    )

    grader = f"swebench:{EVALUATOR_VERSION}"
    output = dict(
        task_id="task",
        content_id="content",
        repetition=0,
        snapshot_id=snapshot_id,
        model_patch="preview" if named_patch else "fixed patch",
        trace=[dict(agent_id=backend)],
    )
    trace = archive.write_json_artifact("agent-outputs/result.json", output)
    execution = dict(status="completed", output=output, artifacts=[trace])
    if named_patch:
        patch = archive.write_artifact("agent-outputs/git.patch", b"fixed patch")
        execution["artifacts"].append(patch)
        execution["result_artifacts"] = {"git_patch": patch}
    grade = archive.write_json_artifact("swebench-grades/result.json", dict(resolved=1))
    report = archive.write_json_artifact(
        "evaluations/fixture/1.json",
        dict(
            kind="report",
            report=dict(
                run_id=archive.run_id,
                evaluation_id=evaluation_id,
                snapshot_id=snapshot_id,
                split=split,
                complete=True,
                conditions=dict(grader=grader, tasks=[["task", "content"]]),
                items=[
                    dict(
                        task_id="task",
                        snapshot_id=snapshot_id,
                        repetition=0,
                        status="graded",
                        score_source="graded",
                        scores=dict(resolved=1),
                        calls=[
                            dict(stage="execute", result=execution),
                            dict(stage="grade", result=dict(artifacts=[grade])),
                        ],
                    )
                ],
            ),
        ),
    )
    archive.append(
        dict(
            kind="evaluation_recorded",
            run_id=archive.run_id,
            record_id=f"fixture:{evaluation_id}",
            occurred_at="2026-11-19T15:00:00+08:00",
            evaluation_id=evaluation_id,
            snapshot=dict(run_id=archive.run_id, snapshot_id=snapshot_id),
            purpose=split,
            conditions=dict(
                split=split, task_ids=["task"], task_set_id="fixture", grader_id=grader, runtime_id="fixture"
            ),
            metrics=dict(resolved=1),
            metadata=dict(complete=True),
            artifacts=[report, grade],
        )
    )
    return snapshot_id, grade


@pytest.mark.parametrize(
    ("evaluation_id", "split", "backend"),
    [("frozen-test", "test", "dsh"), ("attempt-0:train", "train", "jiuwenswarm")],
)
@pytest.mark.parametrize("named_patch", [False, True])
def test_reference_is_read_only_and_requires_committed_evidence(
    tmp_path,
    evaluation_id,
    split,
    backend,
    named_patch,
):
    snapshot_id, grade = _archived_reference(
        tmp_path,
        evaluation_id=evaluation_id,
        split=split,
        backend=backend,
        named_patch=named_patch,
    )
    run = tmp_path / "run"
    before = {path.relative_to(run): path.read_bytes() for path in run.rglob("*") if path.is_file()}

    def reference():
        if backend == "dsh":
            return read_reference(tmp_path, {"task"}, allow_subset=True)
        return read_historical_parent(tmp_path, {"task"})

    result = reference()
    assert (result["run_id"], result["snapshot_id"], result["evaluation_id"]) == (
        "old-run",
        snapshot_id,
        evaluation_id,
    )
    (item,) = result["items"]
    assert item["evidence"]["patch_sha256"] == sha256(b"fixed patch").hexdigest()
    assert item["evidence"]["grade"] == grade
    assert item["evidence"]["resolved"] == 1
    with pytest.raises(ValueError, match="record_format"):
        read_evaluation(tmp_path, evaluation_id)
    with pytest.raises(ValueError, match="record_format"):
        validate(run, None)
    assert {path.relative_to(run): path.read_bytes() for path in run.rglob("*") if path.is_file()} == before

    if named_patch:
        patch = run / "agent-outputs/git.patch"
        patch.write_bytes(b"changed patch")
        with pytest.raises(ValueError, match="differ|changed"):
            reference()
        patch.write_bytes(b"fixed patch")

    (run / grade["path"]).write_text('{"resolved":0}')
    with pytest.raises((ArchiveError, ValueError), match="changed"):
        reference()
