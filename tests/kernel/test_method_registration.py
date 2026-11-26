# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Resource contracts, actual prompts and candidate edits for bundled methods."""

import pytest

from corsi.kernel.evaluation.managed import construct
from corsi.kernel.registry import builtin_registry
from tests.support.method_operators_fixtures import obj

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "name,stage,kind",
    [
        ("gepa_reflection", "diagnose", "instruction"),
        ("ace_reflection", "diagnose", "playbook"),
        ("opro_history", "diagnose", "instruction"),
        ("gepa_instruction", "optimize", "instruction"),
        ("ace_playbook", "optimize", "playbook"),
        ("opro_instruction", "optimize", "instruction"),
    ],
)
def test_registered_classes_construct_through_public_metadata(name, stage, kind):
    entry = builtin_registry().resolve(stage, name)
    config = dict(optimization_object=obj(kind))
    config.update(
        components={"instructions": ["main.py"]}
    ) if stage == "diagnose" else config.update(objective="Improve")
    instance = construct(dict(module=entry.module, name=entry.implementation, config=config))
    assert instance.optimization_object == obj(kind)
