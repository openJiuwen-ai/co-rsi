# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""The published RRSI entry selects its canonical stages and split sizes."""

from corsi.run.experiment import load_experiment
from tests.support.paths import PROJECT

ROOT = PROJECT / "experiments"


def test_rrsi_entry_loads_canonical_counts_and_stages_without_a_run():
    config = load_experiment(
        ROOT.parent / "examples/searchqa_harness/variants/liteagent-rrsi.yaml"
    )["config"]
    assert config["benchmark"]["config"]["counts"] == dict(train=40, val=40, test=100)
    assert config["orchestrator"]["use"] == "rrsi"
    assert set(config["orchestrator"]["operators"]) == {
        "select",
        "rollout",
        "diagnose",
        "optimize",
        "filter",
        "gate",
    }
