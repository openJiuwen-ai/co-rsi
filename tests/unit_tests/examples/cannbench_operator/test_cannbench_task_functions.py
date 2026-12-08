# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import pytest

from corsi.contracts.interfaces import FilterContext
from corsi.contracts.models import ScopeView
from examples.cannbench_operator.checks import check_artifact
from examples.cannbench_operator.gate import admit, admit_exploration


def report(score=50, correct=1, status="graded", complete=True):
    return dict(
        split="val",
        complete=complete,
        conditions={"identity": "fixed"},
        metrics=dict(score=score, correct=correct),
        items=[dict(status=status, scores=dict(correct=correct))],
    )


@pytest.mark.parametrize(
    "score,correct,status,complete,accepted",
    [
        (60, 1, "graded", True, True),
        (90, 0.9, "graded", True, False),
        (50, 1, "graded", True, False),
        (50.1, 1, "graded", True, False),
        (90, 1, "error", True, False),
        (90, 1, "graded", False, False),
    ],
)
def test_task_gate_preserves_formal_correctness_and_gain(score, correct, status, complete, accepted):
    assert admit(report(score, correct, status, complete), report(), pairwise=None, ctx=None).accepted is accepted


def test_task_gate_rejects_changed_conditions():
    child = report(60)
    child["conditions"] = {"identity": "different"}
    with pytest.raises(ValueError, match="Incomparable"):
        admit(child, report(), pairwise=None, ctx=None)


@pytest.mark.parametrize(
    "score,correct,complete,accepted",
    [
        (20, 1, True, True),
        (50, 1, True, True),
        (90, 0, True, False),
        (90, 1, False, False),
        (float("nan"), 1, True, False),
    ],
)
def test_exploration_retains_slower_correct_versions(score, correct, complete, accepted):
    assert (
        admit_exploration(report(score, correct, complete=complete), report(), pairwise=None, ctx=None).accepted
        is accepted
    )


@pytest.mark.parametrize(
    "change,accepted",
    [
        ({"project/kernel.cpp": b"new"}, True),
        ({"project/DELIVERY.md": b"note"}, False),
        ({"project/binary.so": b"binary"}, False),
        ({"context/cases.csv": b"changed"}, False),
    ],
)
def test_task_filter_checks_source_delivery(change, accepted):
    paths = ("project/build.sh", "project/setup.py", "project/cann_bench/__init__.py", "project/kernel.cpp")
    files = dict.fromkeys(paths, b"original")
    parent = ScopeView("parent", files)
    candidate = ScopeView("candidate", dict(files, **change))
    context = FilterContext(call_id="source-delivery")
    assert check_artifact(parent, candidate, (), None, context).accepted is accepted
