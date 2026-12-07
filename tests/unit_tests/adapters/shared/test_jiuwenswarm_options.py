# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Jiuwen transport capabilities and gateway receipts stay separate from native options."""

import pytest

from corsi.adapters.shared.harness_options import native_llm, native_options, normalize_native
from corsi.adapters.targets.harness.legacy import SnapshotHarness
from tests.unit_tests.adapters.jiuwenswarm_options import native


def test_task_bridge_policy_does_not_change_fixed_native_model_api(monkeypatch):
    config = SnapshotHarness.normalize_config(
        native(
            container_image="fixture:jiuwen",
            model_only_network=True,
            trusted_model_gateway=True,
            upstream_stream=True,
            max_turns=3,
            max_calls=10,
            reasoning_effort="high",
        ),
        base_dir=None,
    )
    monkeypatch.setenv("MODEL_NAME", "fixture-model")
    llm = native_llm(config)
    assert set(llm) == {"api_key", "base_url", "model_name", "max_tokens"}
    assert config["model_api"] == "auto"
    options = native_options(config)
    assert options["max_calls"] == 10 and options["max_turns"] == 3
    assert options["gateway_reasoning_effort"] == "high"


@pytest.mark.parametrize(
    "options",
    [
        dict(max_calls=3),
        dict(reasoning_effort="high"),
        dict(llm_max_retries=1),
        dict(enable_file_tools=True),
        dict(model_api="chat_completions"),
        dict(container_image="fixture:jiuwen"),
        dict(trusted_model_gateway=True),
        dict(upstream_stream="yes"),
        dict(upstream_stream=True, max_calls=0),
    ],
)
def test_unsupported_or_ineffective_policy_is_rejected(options):
    with pytest.raises(ValueError):
        normalize_native(native(**options), None)
