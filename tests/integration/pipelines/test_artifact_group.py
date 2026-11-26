# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""One real Recipe: parallel persistent roles, frozen comparisons, independent retention and recovery."""

import json

import pytest

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from tests.support.continuous_session_mutator_fixtures import config as session_config
from tests.support.continuous_session_mutator_fixtures import (
    fixture_import_path as fixture_import_path,
)


@pytest.mark.usefixtures("local_component_checks", "fixture_import_path")
@pytest.mark.parametrize("boundary", ["group:all-proposals-recorded", "promotion:committed"])
def test_group_uses_frozen_opponents_and_resumes_native_roles(tmp_path, boundary):
    seed = tmp_path / "seed"
    (seed / "agents").mkdir(parents=True)
    (seed / "context").mkdir()
    for name in "abc":
        (seed / f"agents/{name}.txt").write_text("5")
    (seed / "context/KNOWLEDGE.md").write_text("Offline task knowledge; rank is owned by the task.")
    (seed / "context/task.json").write_text(
        json.dumps(
            dict(
                num_agents=3,
                agents=[
                    dict(id=name, objective="Role " + name, editable=[f"agents/{name}.txt"])
                    for name in "abc"
                ],
            )
        )
    )
    session = session_config(tmp_path)["session"]
    session.update(
        adapter=dict(module="tests.support.artifact_group", name="Driver"),
        driver=dict(trace=str(tmp_path / "turns.jsonl"), env_names=["PYTHONPATH"]),
    )

    def ref(name):
        return dict(module="tests.support.artifact_group", name=name)

    config = dict(
        schema_version=1,
        name="group-offline",
        target=dict(source=str(seed), include=["agents/**", "context/**"], adapter=ref("Target")),
        scope=dict(editable=["agents/**"], readonly=["context/**"]),
        orchestrator=dict(
            use="artifact_group",
            config=dict(num_agents=3, optimization_workers=3),
            operators=dict(
                select=dict(use="greedy_best"),
                rollout=dict(use="full_or_random_sampler"),
                diagnose=dict(use="raw_passthrough"),
                optimize=dict(
                    use="artifact_single_session", config=dict(session=session, timeout=45)
                ),
                filter=dict(use="syntax_check"),
                gate=dict(
                    use="group_lexicographic",
                    config=dict(criteria=[dict(metric="{agent}.rank", direction="minimize")]),
                ),
            ),
        ),
        loop=dict(
            max_attempts=2,
            stage_timeout=90,
            max_retries=0,
            concurrency=dict(max_operator_calls=3, max_active_workers=6),
        ),
        evaluation=dict(
            benchmark=ref("Benchmark"),
            primary_metric="a.rank",
            execution_timeout=10,
            grading_timeout=10,
            total_timeout=60,
            recovery=dict(max_retries=0),
        ),
    )
    directory = tmp_path / "run"

    def checkpoint(label):
        if label == boundary:
            raise RuntimeError("simulated group interruption")

    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=directory) as run:
        run._kernel.checkpoint = checkpoint
        with pytest.raises(RuntimeError, match="simulated group interruption"):
            run.run()
        assert (tmp_path / "turns.jsonl").exists(), [
            row["event"].get("reason") for row in run._kernel.archive.query(kind="attempt_finished")
        ]
    before = (tmp_path / "turns.jsonl").read_text().splitlines()
    assert len(before) == 3
    with resume_run(directory) as run:
        result = run.run()
        assert len(result["group_rounds"]) == 2
        for round in result["group_rounds"]:
            assert {name: d["status"] for name, d in round["decisions"].items()} == {
                "a": "promoted",
                "b": "rejected_gate",
                "c": "rejected_gate",
            }
    turns = [json.loads(line) for line in (tmp_path / "turns.jsonl").read_text().splitlines()]
    assert len(turns) == 6
    for name in "abc":
        own = sorted([row for row in turns if row["role"] == name], key=lambda row: row["round"])
        assert [row["sequence"] for row in own] == [1, 2]
        assert len({row["session"] for row in own}) == 1
        assert own[0]["before"] == dict(a="5", b="5", c="5")
        assert own[1]["before"] == dict(a="4", b="5", c="5")
    calls = [json.loads(line) for line in (directory / "task-calls.jsonl").read_text().splitlines()]
    assert len(calls) == 24  # 3 parent seats + 3 candidates x 3 seats, twice.
    for index, round in enumerate(result["group_rounds"]):
        current = [row for row in calls if row["plan"]["round"] == index]
        assert len({row["plan"]["seed"] for row in current}) == 1
        assert all(row["plan"]["order"] in round["orders"] for row in current)
        frozen = dict(a=str(5 - index), b="5", c="5")
        assert all(
            sum(row["values"][name] != frozen[name] for name in "abc") <= 1 for row in current
        )
    store = SnapshotStore(directory, FileRules(lambda _: True, "group-test"), create=False)
    selected = store.load(result["selected_version"])
    assert {name: selected.files[f"agents/{name}.txt"].content for name in "abc"} == dict(
        a=b"3", b=b"5", c=b"5"
    )
    with resume_run(directory) as run:
        assert run.run() == result
    assert len((tmp_path / "turns.jsonl").read_text().splitlines()) == 6
    assert len((directory / "task-calls.jsonl").read_text().splitlines()) == 24

    if boundary == "promotion:committed":
        from corsi.checkpoint.branch import create

        output = tmp_path / "branch"
        create(directory, output, selection=dict(source_run_id=result["run_id"], checkpoint_id="round:1"))
        directory.rename(tmp_path / "moved-source")
        with resume_run(output) as run:
            branched = run.run()
            assert branched["selected_version"] == result["selected_version"]
            assert branched["group_rounds"][1]["orders"] == result["group_rounds"][1]["orders"]
        calls = [json.loads(line) for line in (output / "task-calls.jsonl").read_text().splitlines()]
        assert len(calls) == 12
        assert all(row["plan"]["round"] == 1 for row in calls)
