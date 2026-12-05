# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared optimization object configuration validation."""

import pytest
from corsi.substrate.configuration import ConfigurationError
from library.common.operators._shared.optimization_object import normalize_object


pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "value",
    [
        None,
        {},
        dict(kind="code", paths=["x"]),
        dict(kind="instruction", paths=[]),
        dict(kind="instruction", paths=["../x"]),
        dict(kind="instruction", paths=["x", "x"]),
        dict(kind="instruction", paths="x"),
        dict(kind="instruction", paths=["x"], extra=True),
    ],
)
def test_bad_object_config(value):
    with pytest.raises(ConfigurationError):
        normalize_object(value, "instruction")
