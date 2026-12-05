# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Session leases preserve identity, serialize turns and refuse uncertain replay."""

from pathlib import Path

import pytest

from corsi.adapters.workers.continuous_session.manager import SessionManager, read_json, write_json


def manager(tmp_path, **changes):
    values = dict(
        scope_id="0123456789abcdef0123456789abcdef", binding="b" * 64, backend="fake-agent"
    )
    values.update(changes)
    return SessionManager(str(tmp_path / "conversation"), **values)


def receipt(lease, **changes):
    result = {
        key: lease.turn[key]
        for key in ("schema", "scope_id", "binding", "backend", "attempt_id", "sequence")
    }
    result.update(
        status="completed", dispatched=True, safe_to_resume=True, native_session_id="native-1"
    )
    result.update(changes)
    write_json(Path(lease.turn["receipt_path"]), result)


def finish(lease, **changes):
    receipt(lease, **changes)
    return lease.validate_delivery()


def test_two_turns_preserve_session_but_align_current_parent(tmp_path):
    first = manager(tmp_path)
    with first.turn(attempt_id="attempt-0", parent_snapshot="a" * 64) as lease:
        assert lease.turn["previous_session_id"] is None
        finish(lease)
    with manager(tmp_path).turn(attempt_id="attempt-1", parent_snapshot="c" * 64) as lease:
        assert lease.turn["previous_session_id"] == "native-1"
        assert lease.turn["parent_snapshot"] == "c" * 64
        finish(lease)
    state = read_json(first.state_file)
    assert state["status"] == "ready"
    assert state["sequence"] == 2
    with pytest.raises(ValueError, match="already dispatched"):
        with first.turn(attempt_id="attempt-1", parent_snapshot="c" * 64):
            pass


def test_concurrent_turn_is_rejected(tmp_path):
    with manager(tmp_path).turn(attempt_id="attempt-0", parent_snapshot="a" * 64) as lease:
        with pytest.raises(BlockingIOError):
            with manager(tmp_path).turn(attempt_id="attempt-1", parent_snapshot="a" * 64):
                pass
        finish(lease)


@pytest.mark.parametrize(
    "attempt", ["attempt-2-tally", "attempt-2-reflection-0", "attempt-2-curate"]
)
def test_ace_calls_use_distinct_supported_turns(tmp_path, attempt):
    with manager(tmp_path).turn(attempt_id=attempt, parent_snapshot="a" * 64) as lease:
        finish(lease)
    assert read_json(manager(tmp_path).state_file)["last_turn"]["attempt_id"] == attempt


@pytest.mark.parametrize("attempt", ["attempt-0-candidate-1", "attempt-99-candidate-0"])
def test_batch_siblings_require_verified_forks(tmp_path, attempt):
    with pytest.raises(ValueError, match="Batch siblings"):
        with manager(tmp_path).turn(attempt_id=attempt, parent_snapshot="a" * 64):
            pass
    assert not manager(tmp_path).state_file.exists()


@pytest.mark.parametrize(
    "attempt", ["../attempt-1", "attempt-1/", "attempt-x", "attempt-1-extra", ""]
)
def test_invalid_attempts_fail_before_state_creation(tmp_path, attempt):
    with pytest.raises(ValueError, match="Invalid attempt"):
        with manager(tmp_path).turn(attempt_id=attempt, parent_snapshot="a" * 64):
            pass
    assert not manager(tmp_path).state_file.exists()


def test_predispatch_failure_is_safe_but_does_not_replay_attempt(tmp_path):
    m = manager(tmp_path)
    with pytest.raises(RuntimeError, match="preflight"):
        with m.turn(attempt_id="attempt-0", parent_snapshot="a" * 64) as lease:
            receipt(
                lease,
                status="failed",
                dispatched=False,
                safe_to_resume=True,
                native_session_id=None,
            )
            raise RuntimeError("preflight")
    assert read_json(m.state_file)["status"] == "ready"
    assert read_json(m.state_file)["sequence"] == 0
    with pytest.raises(ValueError, match="already dispatched"):
        with m.turn(attempt_id="attempt-0", parent_snapshot="a" * 64):
            pass
    with m.turn(attempt_id="attempt-1", parent_snapshot="a" * 64) as lease:
        finish(lease)


def test_uncertain_dispatch_blocks_future_turns(tmp_path):
    m = manager(tmp_path)
    with pytest.raises(RuntimeError, match="interrupted"):
        with m.turn(attempt_id="attempt-0", parent_snapshot="a" * 64):
            raise RuntimeError("interrupted")
    assert read_json(m.state_file)["status"] == "blocked"
    with pytest.raises(ValueError, match="uncertain"):
        with m.turn(attempt_id="attempt-1", parent_snapshot="a" * 64):
            pass


def test_completed_import_failure_records_failed_but_session_is_safe(tmp_path):
    m = manager(tmp_path)
    with pytest.raises(RuntimeError, match="Scope"):
        with m.turn(attempt_id="attempt-0", parent_snapshot="a" * 64) as lease:
            finish(lease)
            raise RuntimeError("Scope")
    state = read_json(m.state_file)
    assert state["status"] == "ready"
    assert state["native_session_id"] == "native-1"
    assert state["last_turn"]["status"] == "failed"


@pytest.mark.parametrize(
    "field,value",
    [
        ("scope_id", "other-run"),
        ("binding", "c" * 64),
        ("backend", "other-agent"),
        ("sequence", 12),
        ("attempt_id", "attempt-2"),
    ],
)
def test_mismatched_receipt_blocks(tmp_path, field, value):
    m = manager(tmp_path)
    with pytest.raises(ValueError, match="receipt identity"):
        with m.turn(attempt_id="attempt-0", parent_snapshot="a" * 64) as lease:
            receipt(lease, **{field: value})
            lease.validate_delivery()
    assert read_json(m.state_file)["status"] == "blocked"


def test_native_session_cannot_change_between_turns(tmp_path):
    m = manager(tmp_path)
    with m.turn(attempt_id="attempt-0", parent_snapshot="a" * 64) as lease:
        finish(lease)
    with pytest.raises(ValueError, match="expected native conversation"):
        with m.turn(attempt_id="attempt-1", parent_snapshot="a" * 64) as lease:
            finish(lease, native_session_id="different")
    assert read_json(m.state_file)["status"] == "blocked"


@pytest.mark.parametrize(
    "changes",
    [dict(binding="c" * 64), dict(scope_id="fedcba9876543210"), dict(backend="another-agent")],
)
def test_other_run_identity_cannot_reuse_checkpoint(tmp_path, changes):
    with manager(tmp_path).turn(attempt_id="attempt-0", parent_snapshot="a" * 64) as lease:
        finish(lease)
    with pytest.raises(ValueError, match="different run or Agent"):
        with manager(tmp_path, **changes).turn(attempt_id="attempt-1", parent_snapshot="a" * 64):
            pass


def test_return_without_receipt_is_not_success(tmp_path):
    m = manager(tmp_path)
    with pytest.raises(ValueError, match="lacks a valid session receipt"):
        with m.turn(attempt_id="attempt-0", parent_snapshot="a" * 64):
            pass
    assert read_json(m.state_file)["status"] == "blocked"


def test_symlink_records_and_root_are_rejected(tmp_path):
    target = tmp_path / "target"
    target.write_text("{}")
    alias = tmp_path / "alias"
    alias.symlink_to(target)
    with pytest.raises(ValueError, match="Invalid session record"):
        read_json(alias)
    with pytest.raises(ValueError, match="must not be a symlink"):
        write_json(alias, {})
    directory = tmp_path / "directory"
    directory.mkdir()
    conversation = tmp_path / "conversation"
    conversation.symlink_to(directory, target_is_directory=True)
    with pytest.raises(ValueError, match="must not be a symlink"):
        manager(tmp_path)
