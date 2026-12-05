# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Complete epoch coverage, deterministic recovery, and YAML compilation."""

import pytest
from tests.support.recipe_components import Benchmark


@pytest.mark.usefixtures("direct_evaluation")
def test_public_runner_epoch_tail_no_cross_split_and_resume(recipe_config, tmp_path):
    from corsi.kernel.assembly import create_run, resume_run
    from corsi.kernel.recipe import normalize_recipe
    from corsi.substrate.reporting import read_report

    recipe_config["evaluation"]["benchmark"].update(
        module=__name__, name="EpochBenchmark"
    )
    recipe_config["orchestrator"]["operators"]["rollout"] = dict(
        module="library.common.operators.rollout.epoch_batch",
        name="EpochBatchSampler",
        config=dict(batch_size=2, num_epochs=2, seed=42),
    )
    # The sampler tests cover the transition between complete epochs. Here the
    # runner needs to deliver one full batch and its tail before branching.
    recipe_config["loop"]["max_attempts"] = 2
    recipe = normalize_recipe(recipe_config, base_dir=tmp_path)
    directory = tmp_path / "run"
    with create_run(recipe, run_dir=directory) as run:
        result = run.run()
        assert result["reason"] == "attempt_limit"
        evaluations = read_report(directory)["evaluations"]
        train = [e for e in evaluations if e["split"] == "train"]
        assert [e["planned"] for e in train] == [2, 1]
        ids = [task[0] for e in train for task in e["conditions"]["tasks"]]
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


class EpochBenchmark(Benchmark):
    @classmethod
    def prepare(cls, config, context):
        result = super().prepare(config, context)
        original = next(task for task in result["tasks"] if task["split"] == "train")
        result["tasks"] = [t for t in result["tasks"] if t["split"] != "train"] + [
            dict(original, task_id=f"train-{i}", content_id=f"train-content-{i}") for i in range(3)
        ]
        return result
