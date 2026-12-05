# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Benchmark preparation must provide the splits required by the Recipe."""

import pytest

from corsi.kernel.assembly import PreparationCall, RunConflict, _validate_prepared, create_run
from tests.unit_tests.kernel.prepared_splits import SplitBenchmark, configure
from tests.support.recipe import resolve


@pytest.mark.parametrize(
    "attempts,splits",
    [
        (1, ["sealed"]),
        (1, ["train", "sealed"]),
        (1, ["gate", "sealed"]),
        (0, []),
        (0, ["train", "sealed"]),
    ],
)
def test_prepared_splits_must_match_search_mode(recipe_config, tmp_path, attempts, splits):
    config = configure(recipe_config, attempts=attempts, splits=splits)
    benchmark = config["evaluation"]["benchmark"]
    benchmark["config"] = SplitBenchmark.resolve_config(benchmark["config"], base_dir=tmp_path)
    prepared = PreparationCall.prepare(
        benchmark, dict(directory=str(tmp_path), run_id="split-check",
                        execution_id="prepare", deadline=None)
    )
    with pytest.raises(RunConflict, match="required task splits"):
        _validate_prepared(prepared, tmp_path, config)


@pytest.mark.usefixtures("local_component_checks")
def test_public_run_reports_missing_validation_split(recipe_config, tmp_path):
    recipe = resolve(configure(recipe_config, attempts=1, splits=["train", "sealed"]), tmp_path)
    directory = tmp_path / "run"
    with pytest.raises(RunConflict, match="required task splits"):
        with create_run(recipe, run_dir=directory):
            pytest.fail("Search accepted a benchmark without Validation tasks")
    assert not (tmp_path / "model.jsonl").exists()
