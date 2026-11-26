# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Opt-in continuous Optimize behavior through the real supervised subprocess path."""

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


def test_config_normalization_and_existing_agent_cannot_bypass_driver(tmp_path):
    value = config(tmp_path)
    normalized = ContinuousSessionMutator.normalize_config(value, base_dir=tmp_path)
    assert normalized["session"]["history_policy"] == "best_effort"
    assert normalized["agent"]["backend"] == "command"
    assert normalized["agent"]["env"] == ["PYTHONPATH"]
    assert len(normalized["session"]["bundle_digest"]) == 64
    with pytest.raises(ValueError, match="cannot be bypassed"):
        ContinuousSessionMutator(**dict(value, agent=dict(backend="codex")))


def test_instruction_object_is_optional_and_survives_normalization(tmp_path):
    value = config(tmp_path)
    obj = dict(kind="instruction", paths=["main.py"])
    normalized = ContinuousSessionMutator.normalize_config(
        dict(value, optimization_object=obj), base_dir=tmp_path
    )
    assert normalized["optimization_object"] == obj
    assert ContinuousSessionMutator.normalize_config(normalized, base_dir=tmp_path) == normalized
    assert ContinuousSessionMutator(**normalized).optimization_object == obj
    assert "optimization_object" not in ContinuousSessionMutator.normalize_config(
        value, base_dir=tmp_path
    )
    assert not (tmp_path / "conversation").exists()


@pytest.mark.parametrize(
    "obj",
    [
        dict(kind="code", paths=["main.py"]),
        dict(kind="instruction", paths=[]),
        dict(kind="instruction", paths=["main.py", "other.py"]),
        dict(kind="instruction", paths=["../outside.py"]),
        dict(kind="instruction", paths="/absolute"),
        dict(kind="instruction", paths=["main.py"], extra=True),
    ],
)
def test_invalid_instruction_object_is_rejected_before_dispatch(tmp_path, obj):
    with pytest.raises(ValueError, match="optimization_object"):
        ContinuousSessionMutator(**dict(config(tmp_path), optimization_object=obj))
    assert not (tmp_path / "conversation").exists()


@pytest.mark.parametrize(
    "overrides,error",
    [
        (dict(history_policy="full_required"), "full uncompressed"),
        (dict(backend="codex", adapter=None), "No session adapter is enabled"),
        (dict(input_fingerprint="mutable"), "frozen input fingerprint"),
        (dict(scope_id="short"), "unique session scope"),
    ],
)
def test_invalid_session_rejected_before_dispatch(tmp_path, overrides, error):
    with pytest.raises(ValueError, match=error):
        ContinuousSessionMutator(**config(tmp_path, **overrides))
    assert not (tmp_path / "conversation").exists()


@pytest.mark.skipif(os.name != "posix", reason="Managed executor requires POSIX")
def test_two_turns_resume_history_but_use_current_selected_parent(tmp_path, fixture_import_path):
    store, parent, guard, scope = candidate(tmp_path)
    mutator = ContinuousSessionMutator(**config(tmp_path))
    records = []
    # Simulate rejection: CO-RSI selects the original parent again for turn two.
    # Durable conversation must continue, while source starts from that parent.
    for index in range(2):
        turn_records = {}
        with store.edit(parent, guard) as view:
            mutator.optimize(
                view,
                DiagnosisReport(parent.snapshot_id, "Improve visible source"),
                context(scope, turn_records, f"attempt-{index}"),
            )
            assert (
                view.read_bytes("main.py")
                == b"def solve():\n    return 1\n# edited by offline turn\n"
            )
            assert view.read_bytes("reference.txt") == b"read-only"
        records.append(turn_records)
    checkpoint = read_json(tmp_path / "conversation/offline-native.json")
    assert [entry["parent"] for entry in checkpoint["history"]] == [
        "def solve():\n    return 1\n"
    ] * 2
    assert checkpoint["history"][0]["attempt_id"] == "attempt-0"
    assert checkpoint["history"][1]["attempt_id"] == "attempt-1"
    assert (
        records[0]["session-continuity"]["native_session_id"]
        == records[1]["session-continuity"]["native_session_id"]
    )
    assert records[0]["session-continuity"]["resumed"] is False
    assert records[1]["session-continuity"]["resumed"] is True
    assert records[1]["session-continuity"]["history_evidence"] == dict(prior_turns=1)
    assert all(row["agentic-usage"]["complete"] is False for row in records)
    state = read_json(tmp_path / "conversation/session.json")
    assert state["sequence"] == 2 and state["status"] == "ready"
    assert state["attempts"] == ["attempt-0", "attempt-1"]


@pytest.mark.parametrize(
    "change",
    [
        dict(objective="A different optimization objective"),
        dict(timeout=21),
        dict(optimization_object=dict(kind="instruction", paths=["main.py"])),
    ],
)
@pytest.mark.skipif(os.name != "posix", reason="Managed executor requires POSIX")
def test_changed_mutator_configuration_cannot_reuse_conversation(
    tmp_path, fixture_import_path, change
):
    store, parent, guard, scope = candidate(tmp_path)
    original = config(tmp_path)
    with store.edit(parent, guard) as view:
        ContinuousSessionMutator(**original).optimize(
            view, DiagnosisReport(parent.snapshot_id, "Improve"), context(scope, {}, "attempt-0")
        )
    changed = ContinuousSessionMutator(**dict(original, **change))
    with store.edit(parent, guard) as view:
        with pytest.raises(ValueError, match="different run or Agent"):
            changed.optimize(
                view,
                DiagnosisReport(parent.snapshot_id, "Improve"),
                context(scope, {}, "attempt-1"),
            )
    assert len(read_json(tmp_path / "conversation/offline-native.json")["history"]) == 1


@pytest.mark.skipif(os.name != "posix", reason="Managed executor requires POSIX")
def test_scope_tampering_never_partially_imports(tmp_path, fixture_import_path):
    store, parent, guard, scope = candidate(tmp_path)
    with store.edit(parent, guard) as view:
        with pytest.raises(InvalidOperatorOutput, match="non-editable"):
            ContinuousSessionMutator(**config(tmp_path, "readonly")).optimize(
                view,
                DiagnosisReport(parent.snapshot_id, "Improve"),
                context(scope, {}, "attempt-0"),
            )
        assert view.read_bytes("main.py") == parent.files["main.py"].content
        assert view.read_bytes("reference.txt") == b"read-only"
    state = read_json(tmp_path / "conversation/session.json")
    assert state["last_turn"]["status"] == "failed"
    # Native process ended safely; rejection of its delivery is independent.
    assert state["status"] == "ready"
