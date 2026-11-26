# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Nonexecuting syntax checks and required entry validation."""

import pytest

from corsi.contracts.interfaces import FilterContext
from corsi.contracts.models import FileChange, ScopeView
from library.operators.filter.syntax_check import SyntaxCheck

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "source,accepted",
    [
        (b"", True),
        (b"raise RuntimeError('not executed')", True),
        (b"def bad(:", False),
        (b"# coding: not-an-encoding\nx=1", False),
    ],
)
def test_syntax_compile_is_nonexecuting(source, accepted):
    parent, child = ScopeView("p", {}), ScopeView("c", {"x.py": source})
    result = SyntaxCheck().check(
        parent, child, (FileChange("x.py", "added"),), {}, FilterContext(call_id="a")
    )
    assert result.accepted is accepted
    if not accepted:
        assert "x.py" in result.reason


def test_required_entries_and_no_python_changes():
    parent = ScopeView("p", {})
    child = ScopeView("c", {"x.py": b""})
    ctx = FilterContext(call_id="a")
    assert not SyntaxCheck({"x.py": True}).check(parent, child, (), {}, ctx).accepted
    assert not SyntaxCheck({"missing.py": False}).check(parent, child, (), {}, ctx).accepted
    assert (
        "checked_files=0" in SyntaxCheck({"x.py": False}).check(parent, child, (), {}, ctx).reason
    )
