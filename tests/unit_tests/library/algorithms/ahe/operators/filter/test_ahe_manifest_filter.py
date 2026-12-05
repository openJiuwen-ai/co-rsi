# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""The managed AHE Filter checks resources before trusting the manifest."""

import pytest

from corsi.contracts.interfaces import FilterContext
from corsi.contracts.models import FileChange, ScopeSpec, ScopeView
from library.algorithms.ahe.operators.filter.ahe_manifest_filter import AHEManifestFilter
from library.algorithms.ahe.orchestrator import _filter_inputs


def declared(path):
    return dict(path=path, predicted_fix_tasks=[], risk_tasks=[])


@pytest.mark.parametrize(
    "rows,source,expect",
    [
        ([declared("solver.py")], b"x = 2", None),
        ([declared("other.py")], b"x = 2", "paths differ"),
        ([declared("solver.py"), declared("other.py")], b"x = 2", "paths differ"),
        ([], b"x = 2", "paths differ"),
        ([declared("solver.py"), declared("solver.py")], b"x = 2", "duplicate"),
        ({"path": "solver.py"}, b"x = 2", "list of changes"),
        ([declared("../solver.py")], b"x = 2", "invalid change path"),
        ([123], b"x = 2", "invalid change path"),
        ([declared("other.py")], b"x =", "solver.py:"),
    ],
)
def test_resource_and_manifest_checks(rows, source, expect):
    parent = ScopeView("p", {"solver.py": b"x = 1"})
    candidate = ScopeView("c", {"solver.py": source})
    ctx = FilterContext(
        call_id="filter",
        scope=ScopeSpec(("solver.py",)),
        inputs=dict(
            candidate_values=dict(candidate.files),
            reference_values=[dict(parent.files)],
            **_filter_inputs({"manifest": {"changes": rows}}),
        ),
    )
    verdict = AHEManifestFilter().check(
        parent, candidate, (FileChange("solver.py", "modified"),), {}, ctx
    )
    assert verdict.accepted is (expect is None)
    if expect is not None:
        assert expect in verdict.reason
