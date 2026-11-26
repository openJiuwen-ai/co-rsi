# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""New contracts and fixed predecessor wire samples for the naming transition."""


import pytest

from corsi.compatibility import record


def test_opaque_task_content_and_plugin_config_are_not_renamed():
    value = dict(
        split="gate",
        public_input=dict(split="sealed", stage="mutate"),
        output=dict(purpose="gate", stage="guardrail"),
        config=dict(schema_version=1, stage="mutate", split="sealed"),
        source=dict(counts=dict(gate=3, sealed=4)),
    )
    interpreted = record(value)
    assert interpreted["split"] == "val"
    for field in ("public_input", "output", "config", "source"):
        assert interpreted[field] == value[field]


@pytest.mark.parametrize("current,old", [("val", "gate"), ("test", "sealed")])
def test_legacy_cli_counts_normalize_and_duplicate_names_fail(current, old):
    from examples.cannbench_operator.cannbench import _parser

    args = ["init", "--run-dir", "run", "--dataset-root", "data"]
    assert getattr(_parser().parse_args(args + ["--" + old, "3"]), current) == 3
    assert getattr(_parser().parse_args(args + ["--" + current, "3"]), current) == 3
    with pytest.raises(SystemExit) as error:
        _parser().parse_args(args + ["--" + old, "3", "--" + current, "3"])
    assert error.value.code == 2
