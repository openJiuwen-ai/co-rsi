# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Complete epoch coverage, deterministic recovery, and YAML compilation."""

import pytest


@pytest.mark.usefixtures("direct_evaluation")
def test_public_runner_epoch_tail_no_cross_split_and_resume(recipe_config, tmp_path):
    from corsi.kernel.assembly import create_run, resume_run
    from corsi.kernel.recipe import normalize_recipe
    from corsi.substrate.reporting import read_report

    recipe_config["evaluation"]["benchmark"].update(
        module="tests.support.epoch_benchmark", name="EpochBenchmark"
    )
    recipe_config["orchestrator"]["operators"]["rollout"] = dict(
        module="library.operators.rollout.epoch_batch",
        name="EpochBatchSampler",
        config=dict(batch_size=2, num_epochs=2, seed=42),
    )
    # Three tasks are sufficient for a full batch, a tail and two complete epochs.
    recipe_config["loop"]["max_attempts"] = 4
    recipe = normalize_recipe(recipe_config, base_dir=tmp_path)
    directory = tmp_path / "run"
    with create_run(recipe, run_dir=directory) as run:
        result = run.run()
        assert result["reason"] == "attempt_limit"
        evaluations = read_report(directory)["evaluations"]
        train = [e for e in evaluations if e["split"] == "train"]
        assert len(train) == 4
        for epoch in range(2):
            group = train[epoch * 2 : (epoch + 1) * 2]
            assert [e["planned"] for e in group] == [2, 1]
            ids = [task[0] for e in group for task in e["conditions"]["tasks"]]
            assert len(ids) == len(set(ids)) == 3
            assert set(ids) == {f"train-{i}" for i in range(3)}
        assert not any(e["split"] == "test" for e in evaluations)
        run.audit(result["selected_version"])
    before = read_report(directory)
    with resume_run(directory) as run:
        run.run()
        run.audit(result["selected_version"])
    after = read_report(directory)
    assert after["usage"] == before["usage"]
    assert after["evaluations"] == before["evaluations"]

    from corsi.checkpoint.branch import create

    branched = tmp_path / "different-sampler"
    create(
        directory, branched,
        selection=dict(source_run_id=result["run_id"], checkpoint_id="round:1"),
        overrides={
            "loop": {"max_attempts": 2},
            "orchestrator": {"operators": {"rollout": {"config": {"batch_size": 1, "seed": 99}}}},
        },
    )
    with resume_run(branched) as run:
        run.run()
        from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder

        report = EvaluationRecorder(run._kernel.archive).load("attempt-1:train")[-1]["report"]
        assert len(report["conditions"]["tasks"]) == 1
        tasks = ["train-0", "train-1", "train-2"]
        from random import Random

        Random(99).shuffle(tasks)
        assert report["conditions"]["tasks"][0][0] == tasks[1]


@pytest.mark.parametrize("key", ["recipe:identity", "run"])
def test_journal_reuses_pre_move_epoch_identity(tmp_path, key):
    import hashlib
    import json

    from tests.support.recipe import journal

    previous = dict(module="corsi.adapters.operators.epoch_batch", name="EpochBatchSampler")
    current = dict(previous, module="library.operators.rollout.epoch_batch")
    if key == "recipe:identity":

        def identity(binding):
            return dict(
                config=dict(
                    schema_version=1,
                    target={},
                    scope={},
                    orchestrator=dict(operators={"rollout": binding}),
                )
            )
    else:

        def identity(binding):
            return dict(config=dict(implementation_id="recipe-v1", operators={"rollout": binding}))

    payload = json.dumps(identity(previous))
    path = tmp_path / "runtime" / (hashlib.sha256(key.encode()).hexdigest() + ".json")
    path.parent.mkdir()
    path.write_text(payload)
    restored = journal(tmp_path, "before-operator-move")
    assert restored.get(key) == identity(current)
    assert restored.put(key, identity(current)) == identity(current)
    assert path.read_text() == payload
    with pytest.raises(ValueError, match="Runtime identity conflict"):
        restored.put(key, identity(dict(current, name="OtherSampler")))
