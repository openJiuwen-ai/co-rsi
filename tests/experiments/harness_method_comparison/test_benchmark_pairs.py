# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Data and method selection share matching baseline Task conditions."""

import pytest
import yaml

from corsi.run.experiment import load_experiment
from tests.support.experiment_configs import entry, write_single_config
from tests.support.paths import PROJECT

ROOT = PROJECT / "experiments"


@pytest.mark.parametrize(
    "counts", [dict(train=12, val=4, test=16), dict(train=32, val=16, test=32)]
)
def test_custom_size_is_inherited_by_baseline(tmp_path, counts):
    for mode in ("baseline", "evolution"):
        value = entry("searchqa", mode=mode, dataset="sampled")
        value["overrides"] = dict(benchmark=dict(counts=counts), training=dict(batch_size=8))
        path = tmp_path / (mode + ".yaml")
        write_single_config(path, value)
        config = load_experiment(path)["config"]
        assert config["benchmark"]["counts"] == counts
        assert config["loop"]["max_attempts"] == (
            0 if mode == "baseline" else (counts["train"] + 7) // 8
        )


def test_public_research_recipes_load_and_freeze_without_references(tmp_path):
    assert not list(ROOT.glob("*/*/*.yaml"))
    frozen_path = tmp_path / "frozen.yaml"
    for path in sorted(ROOT.glob("*/*.yaml")):
        resolved = load_experiment(path)
        assert resolved["schema_version"] == 3
        assert [source["path"] for source in resolved["sources"]] == [str(path)], path
        frozen_path.write_text(yaml.safe_dump(resolved["config"]))
        assert load_experiment(frozen_path)["sha256"] == resolved["sha256"], path


@pytest.mark.parametrize("method", ["gepa", "opro", "ace", "ahe"])
def test_searchqa_full_pool_method_defaults(method):
    config = load_experiment(
        ROOT / "harness-method-comparison" / f"miniagent-searchqa-{method}-full.yaml"
    )["config"]
    assert config["benchmark"]["counts"] == dict(train="all", val="all", test="all")
    assert config["loop"]["max_attempts"] == 3
    assert config["loop"]["budget"]["token_limit"] is None
    if method == "opro":
        assert "search" not in config["evolution"]
        return
    assert "search" not in config["evolution"]
    algorithm = config["orchestrator"]["config"]
    assert algorithm["max_iterations" if method == "gepa" else "max_steps"] == 3


def test_rrsi_entry_loads_canonical_counts_and_stages_without_a_run():
    config = load_experiment(
        ROOT.parent / "examples/searchqa_harness/variants/miniagent-rrsi.yaml"
    )["config"]
    assert config["benchmark"]["counts"] == dict(train=40, val=40, test=100)
    assert config["orchestrator"]["use"] == "rrsi"
    assert set(config["orchestrator"]["operators"]) == {
        "select",
        "rollout",
        "diagnose",
        "optimize",
        "filter",
        "gate",
    }
