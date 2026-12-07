# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Frozen C profile identity is enforced across public Target boundaries."""

import sys
from copy import deepcopy

import pytest

from corsi.adapters.shared.harness_options import native_options, normalize_native
from corsi.agents.jiuwenswarm.runner import prompt_profile_identity

pytestmark = pytest.mark.unit


def target_config(tmp_path):
    return normalize_native(
        dict(
            backend="jiuwenswarm",
            source_dir=str(tmp_path),
            python_executable=sys.executable,
            prompt_profile="qa_text_v1",
            max_tokens=16384,
        ),
        tmp_path,
    )


def test_profile_identity_is_frozen_and_rechecked_before_adapter_execution(tmp_path):
    frozen = target_config(tmp_path)
    assert frozen["prompt_profile_identity"] == prompt_profile_identity("qa_text_v1")
    assert normalize_native(frozen, tmp_path) == frozen
    assert native_options(frozen)["allowed_tools"] == ()
    changed = deepcopy(frozen)
    changed["prompt_profile_identity"]["runtime_files"]["profile.py"] = "0" * 64
    with pytest.raises(ValueError, match="identity changed"):
        normalize_native(changed, tmp_path)
    with pytest.raises(ValueError, match="identity changed"):
        native_options(changed)
