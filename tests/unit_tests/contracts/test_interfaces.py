# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Immutable operator inputs and abstract interface contracts."""

from dataclasses import FrozenInstanceError

import pytest

from corsi.contracts.interfaces import (
    DiagnoseContext,
    DiagnoseOperator,
    FilterContext,
    FilterOperator,
    GateOperator,
    OptimizeContext,
    OptimizeOperator,
    RolloutOperator,
    SelectOperator,
)
from corsi.contracts.models import OperatorContext, ScopeView

pytestmark = pytest.mark.unit


def test_operator_requires_a_stage_implementation():
    for operator in (
        SelectOperator,
        RolloutOperator,
        DiagnoseOperator,
        OptimizeOperator,
        FilterOperator,
        GateOperator,
    ):
        with pytest.raises(TypeError, match="abstract"):
            operator()


def test_visible_files_are_read_only_and_do_not_alias_producer_mapping():
    files = {"operator.py": b"return 1"}
    view = ScopeView("parent", files)
    files["operator.py"] = b"changed by producer"
    assert view.files["operator.py"] == b"return 1"
    with pytest.raises(TypeError):
        view.files["operator.py"] = b"changed by reader"
    with pytest.raises(FrozenInstanceError):
        view.snapshot_id = "another"


@pytest.mark.parametrize("path", ["", "/root", "../root", "a/../b", "a\\b", "C:x"])
def test_scope_view_rejects_noncanonical_paths(path):
    with pytest.raises(ValueError):
        ScopeView("parent", {path: b"content"})


def test_scope_view_requires_immutable_byte_contents():
    with pytest.raises(TypeError, match="bytes"):
        ScopeView("parent", {"operator.py": bytearray(b"content")})


def test_context_configuration_does_not_alias_caller_state():
    for context in (OperatorContext, DiagnoseContext, OptimizeContext, FilterContext):
        config = {"budget": 2}
        ctx = context(call_id="call", config=config)
        config["budget"] = 100
        assert ctx.config["budget"] == 2
        with pytest.raises(TypeError):
            ctx.config["budget"] = 100


def test_context_rejects_mutable_or_capability_values_in_config():
    for config in ({"mutable": []}, {1: "value"}, {"object": object()}):
        with pytest.raises(TypeError, match="scalar"):
            OperatorContext(call_id="call", config=config)
