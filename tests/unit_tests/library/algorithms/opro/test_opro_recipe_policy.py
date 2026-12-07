# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""OPRO limits and full-pool search configuration."""

from functools import partial
import pytest
from corsi.run.experiment import load_legacy_experiment as load_experiment
from tests.unit_tests.run.experiment_configurations import write_config as _write_config


write_config = partial(_write_config, legacy=True)


@pytest.mark.usefixtures("local_component_checks")
@pytest.mark.parametrize("limit", [0, -1, False])
def test_opro_invalid_history_limit_is_rejected_before_preparation(recipe_config, tmp_path, limit):
    from corsi.kernel.recipe import RecipeError, normalize_recipe
    from corsi.run.native_methods import method_recipe

    recipe_config["orchestrator"] = method_recipe("opro")["orchestrator"]
    recipe_config["orchestrator"]["operators"]["diagnose"]["config"]["history_limit"] = limit
    with pytest.raises(RecipeError, match="history_limit"):
        normalize_recipe(recipe_config, base_dir=tmp_path)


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
