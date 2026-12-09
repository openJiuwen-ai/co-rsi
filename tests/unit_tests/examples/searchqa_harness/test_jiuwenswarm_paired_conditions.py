# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Published comparison controls retain their authored conditions."""

import yaml

from tests.support.paths import PROJECT

STUDY = PROJECT / "examples/searchqa_harness/variants/jiuwenswarm-sampled"


def test_published_component_comparison_keeps_task_and_search_budgets():
    native, baseline, reference = (
        yaml.safe_load(path.read_bytes())
        for path in (
            STUDY / "jiuwenswarm-searchqa-component.yaml",
            STUDY / "jiuwenswarm-searchqa-baseline.yaml",
            PROJECT / "examples/searchqa_harness/searchqa.yaml",
        )
    )
    for key in ("benchmark", "evaluation", "system_prompt"):
        assert native[key] == baseline[key] == reference[key]
    assert native["agent"]["target"] == baseline["agent"]["target"]
    assert native["training"] == reference["training"]
    assert native["training"]["batch_size"] == 8
    assert native["loop"]["max_attempts"] == reference["loop"]["max_attempts"] == 4


def test_prompt_only_control_changes_scope_without_changing_study_inputs():
    full, prompt = (
        yaml.safe_load((STUDY / f"jiuwenswarm-searchqa-{name}.yaml").read_bytes())
        for name in ("component", "component-prompt")
    )
    for key in ("agent", "benchmark", "evaluation", "training", "loop", "system_prompt"):
        assert full[key] == prompt[key]
    assert prompt["evolution"]["editable_components"] == ["prompt"]
    assert set(prompt["evolution"]["readonly_components"]) == {"skill", "config"}
