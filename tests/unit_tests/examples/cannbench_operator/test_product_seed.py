# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Check the frozen task seed and the Recipe's knowledge precondition."""

import pytest

from examples.cannbench_operator.cannbench_product import build_recipe, prepare_seed
from tests.unit_tests.adapters.benchmarks.cannbench.product_inputs import inputs
from tests.unit_tests.examples.cannbench_operator.knowledge_files import resources


def test_task_files_are_frozen_and_source_bundle_is_preserved(tmp_path):
    dataset, source, _ = inputs(tmp_path)
    bundle = resources(tmp_path / "bundle")
    seed = prepare_seed(source, tmp_path / "seed", dataset_root=dataset, operator="level1/exp", knowledge_dir=bundle)
    for name in ("KNOWLEDGE.md", "task.json", "DIAGNOSIS.md", "IMPLEMENT.md"):
        assert (seed / "context" / name).is_file()
    assert (seed / "context/knowledge/ROUTING.md").read_bytes() == (bundle / "ROUTING.md").read_bytes()
    assert not (seed / "context/golden.py").exists()
    (bundle / "ROUTING.md").write_text("external change")
    assert (seed / "context/knowledge/ROUTING.md").read_text() != "external change"


def test_formal_recipe_rejects_missing_knowledge_before_agent_launch(tmp_path):
    dataset, source, _ = inputs(tmp_path)
    seed = prepare_seed(source, tmp_path / "seed", dataset_root=dataset, operator="level1/exp")
    with pytest.raises(ValueError, match="prepared knowledge snapshot"):
        build_recipe(dataset, seed, operator="level1/exp", evaluation=dict(command="unused", timeout=10))
