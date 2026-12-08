# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""New contracts and fixed predecessor wire samples for the naming transition."""

import json

import pytest

from corsi.adapters.benchmarks.binding import resolve_reference
from corsi.compatibility import (
    normalize_legacy_jiuwen_bindings,
    record,
)
from corsi.kernel.assembly import RunConflict, resume_run
from corsi.run.run_format import FORMAT_FILE


def test_benchmark_rejects_legacy_selection_and_archive(tmp_path):
    with pytest.raises(ValueError, match="use/variant or module/name"):
        resolve_reference({"name": "hotpotqa", "scoring": "hotpot_answer_em_f1"})
    selected = resolve_reference({"use": "hotpotqa", "config": {"manifest": "manifest.json"}})
    assert selected["module"] == "adapters.benchmarks.hotpotqa.benchmark"
    marker = {"schema_version": 1, "record_format": "recipe-v1-orchestrator", "framework_version": "previous"}
    (tmp_path / FORMAT_FILE).write_text(json.dumps(marker))
    with pytest.raises(RunConflict, match="run-format.json.record_format"):
        with resume_run(tmp_path):
            pytest.fail("An old Benchmark archive was opened")


def test_legacy_jiuwen_operator_binding_still_accepts_original_keywords():
    operators = {
        "rollout": {
            "module": "library.common.operators.rollout.epoch_batch",
            "name": "EpochBatchSampler",
        },
        "gate": {"use": "ahe_attribution_gate"},
    }
    normalize_legacy_jiuwen_bindings(
        experiment={
            "agent": {"backend": "jiuwenswarm"},
            "benchmark": {"name": "searchqa"},
            "evolution": {"strategy": "ahe"},
            "orchestrator": {"use": "ahe", "operators": operators},
        }
    )
    assert operators == {"rollout": {"use": "full_or_random_sampler"}}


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
