# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Root-level modules are reserved for shared package infrastructure."""

from tests.support.paths import PROJECT


def test_operator_helpers_are_organized_by_consumers():
    assert {path.name for path in (PROJECT / "library/common/operators").glob("*.py")} == {
        "__init__.py",
        "_artifact_task.py",
        "_task_function.py",
    }


def test_every_algorithm_has_one_recipe_and_its_own_orchestrator():
    from corsi.orchestration.assembly import load
    from corsi.run.native_methods import method_recipe

    algorithms = PROJECT / "library/algorithms"
    assert {path.name for path in algorithms.iterdir() if (path / "recipe.yaml").exists()} == {
        "gepa",
        "ace",
        "ahe",
        "rrsi",
        "opro",
        "skillopt",
    }
    for method in ("gepa", "ace", "ahe", "rrsi", "opro", "skillopt"):
        use = "population" if method == "gepa" else method
        assert load(use).__name__ == f"library.algorithms.{method}.orchestrator"
        if method != "rrsi":
            assert method_recipe(method)["orchestrator"]["use"] == use
