# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Required text-profile deployment is explicit, immutable and outside candidate data."""

import pytest


@pytest.mark.parametrize("selected", [None, "native", "qa_text_v1"])
def test_public_target_config_chain_selects_only_qa_empty_tool_policy(selected):
    from corsi.adapters.shared.backends import create_target
    from corsi.adapters.shared.harness_options import native_options
    from corsi.adapters.targets.harness.legacy import SnapshotHarness

    options = dict(
        backend="jiuwenswarm", source_dir="/fixed/swarm", python_executable="/fixed/python"
    )
    if selected is not None:
        options["prompt_profile"] = selected
    normalized = SnapshotHarness.normalize_config(options, base_dir=None)
    adapter = create_target(
        dict(api_key="local", base_url="http://127.0.0.1:1/v1", model_name="neutral"),
        "jiuwenswarm",
        **native_options(normalized),
    )
    assert adapter.prompt_profile == ("qa_text_v1" if selected == "qa_text_v1" else None)
    assert adapter.allowed_tools == (
        frozenset() if selected == "qa_text_v1" else frozenset({"read_file"})
    )
