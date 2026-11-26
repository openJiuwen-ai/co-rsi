# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Source ownership, delivery-only mutation, independent verification and promotion."""

from corsi.adapters.benchmarks.cannbench.product import CannBenchProductBenchmark
from examples.cannbench_operator.cannbench_product import prepare_seed
from tests.support.cannbench_product import inputs


def test_seed_imports_source_and_freezes_specs(tmp_path):
    dataset, source, _ = inputs(tmp_path)
    (source / "dist").mkdir()
    (source / "dist/old.whl").write_bytes(b"old build")
    seed = prepare_seed(source, tmp_path / "seed", dataset_root=dataset, operator="level1/exp")
    assert (seed / "project/cann_bench/__init__.py").read_bytes() == (
        source / "cann_bench/__init__.py"
    ).read_bytes()
    assert not (seed / "project/dist").exists()
    assert (seed / "context/proto.yaml").exists()
    assert not (seed / "context/golden.py").exists()


def test_single_operator_suite_semantics_are_explicit(tmp_path):
    dataset, _, _ = inputs(tmp_path)
    config = CannBenchProductBenchmark.normalize_config(
        dict(
            dataset_root=str(dataset),
            operators=["level1/exp"],
            train=1,
            gate=1,
            mode="official",
            eval=dict(command="evaluate", timeout=60),
        ),
        base_dir=None,
    )
    prepared = CannBenchProductBenchmark.prepare(config, None)
    assert [t["split"] for t in prepared["tasks"]] == ["train", "val"]
    assert len({t["task_id"] for t in prepared["tasks"]}) == 2
    assert len({t["public_input"]["spec_dir"] for t in prepared["tasks"]}) == 1
    assert prepared["conditions"]["grading"]["suite_policy"] == "shared-public-suite"
    instance = CannBenchProductBenchmark.from_runtime(
        config, dict(directory=str(tmp_path), run_id="test", conditions=prepared["conditions"])
    )
    assert instance.mode == "official"
