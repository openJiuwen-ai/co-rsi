# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Continuous-session rollback and timeout in the supervised run."""

import os

import pytest

from corsi.adapters.workers.continuous_session.manager import read_json
from corsi.contracts.models import DiagnosisReport
from corsi.contracts.validation import InvalidOperatorOutput
from library.operators.optimize.continuous_session_mutator import ContinuousSessionMutator
from tests.support.candidate_factory import candidate
from tests.support.continuous_session_mutator_fixtures import config, context
from tests.support.continuous_session_mutator_fixtures import (
    fixture_import_path as fixture_import_path,
)


@pytest.mark.skipif(os.name != "posix", reason="Managed executor requires POSIX")
def test_native_conversation_survives_parent_change_then_rollback(tmp_path, fixture_import_path):
    store, parent, guard, scope = candidate(tmp_path)
    with store.edit(parent, guard) as view:
        view.write_bytes("main.py", b"def solve():\n    return 99\n")
        alternate = store.create_candidate(parent, view).snapshot
    mutator = ContinuousSessionMutator(**config(tmp_path))
    for index, selected in enumerate((parent, alternate, parent)):
        with store.edit(selected, guard) as view:
            mutator.optimize(
                view,
                DiagnosisReport(selected.snapshot_id, "Improve"),
                context(scope, {}, f"attempt-{index}"),
            )
            assert (
                view.read_bytes("main.py")
                == selected.files["main.py"].content + b"# edited by offline turn\n"
            )
    history = read_json(tmp_path / "conversation/offline-native.json")["history"]
    assert [row["parent_snapshot"] for row in history] == [
        parent.snapshot_id,
        alternate.snapshot_id,
        parent.snapshot_id,
    ]
    assert [row["parent"] for row in history] == [
        "def solve():\n    return 1\n",
        "def solve():\n    return 99\n",
        "def solve():\n    return 1\n",
    ]


@pytest.mark.skipif(os.name != "posix", reason="Managed executor requires POSIX")
def test_outer_timeout_cannot_import_or_silently_resume(tmp_path, fixture_import_path):
    store, parent, guard, scope = candidate(tmp_path)
    value = config(tmp_path, "hang")
    value["timeout"] = 3
    with store.edit(parent, guard) as view:
        with pytest.raises(InvalidOperatorOutput, match="did not finish successfully"):
            ContinuousSessionMutator(**value).optimize(
                view,
                DiagnosisReport(parent.snapshot_id, "Improve"),
                context(scope, {}, "attempt-0"),
            )
        assert view.read_bytes("main.py") == parent.files["main.py"].content
    assert read_json(tmp_path / "conversation/session.json")["status"] == "blocked"
    assert (tmp_path / "conversation/offline-native.json").is_file(), (
        "The fixture must actually dispatch"
    )
