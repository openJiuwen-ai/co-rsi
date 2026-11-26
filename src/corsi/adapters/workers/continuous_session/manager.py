# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Host-owned, fail-closed conversation checkpoints for supervised mutations."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from filelock import lock_descriptor

SCHEMA = "corsi.session-operator.v1"


def write_json(path: Path, value: dict) -> None:
    """Publish a small JSON record atomically without following the destination."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.is_symlink():
        raise ValueError("Session record must not be a symlink")
    fd, temp = tempfile.mkstemp(prefix=".session-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, sort_keys=True, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def read_json(path: Path) -> dict:
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 1024 * 1024:
        raise ValueError("Invalid session record")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("Session record must be an object")
    return value


class SessionManager:
    """A single serialized conversation. Never guesses whether an interrupted call ran."""

    def __init__(self, directory: str, *, scope_id: str, binding: str, backend: str):
        root = Path(directory)
        if not root.is_absolute() or not re.fullmatch(r"[A-Za-z0-9_-]{16,128}", scope_id):
            raise ValueError("An absolute session directory and unique scope id are required")
        if not re.fullmatch(r"[0-9a-f]{64}", binding):
            raise ValueError("Invalid session binding")
        if root.is_symlink():
            raise ValueError("Session directory must not be a symlink")
        self.root = root.resolve()
        self.scope_id, self.binding, self.backend = scope_id, binding, backend
        self.state_file = self.root / "session.json"

    @contextmanager
    def turn(self, *, attempt_id: str, parent_snapshot: str):
        if not isinstance(attempt_id, str) or not re.fullmatch(
            r"attempt-\d+(?:-candidate-\d+|-reflection-\d+|-tally|-curate|-agent-[A-Za-z0-9_-]{1,64})?",
            attempt_id,
        ):
            raise ValueError("Invalid attempt identity")
        if "-candidate-" in attempt_id:
            raise ValueError("Batch siblings require a separate verified fork strategy")
        if not re.fullmatch(r"[0-9a-f]{64}", parent_snapshot or ""):
            raise ValueError("Invalid parent snapshot")
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.root.is_symlink():
            raise ValueError("Session directory must not be a symlink")
        lock_path = self.root / "session.lock"
        if lock_path.is_symlink():
            raise ValueError("Session lock must not be a symlink")
        with lock_path.open("a+b") as lock:
            if not lock_descriptor(lock.fileno(), blocking=False):
                raise BlockingIOError("Lock is held")
            state = (
                read_json(self.state_file)
                if self.state_file.exists()
                else dict(
                    schema=SCHEMA,
                    scope_id=self.scope_id,
                    binding=self.binding,
                    backend=self.backend,
                    status="ready",
                    sequence=0,
                    native_session_id=None,
                    attempts=[],
                )
            )
            if (
                state.get("schema") != SCHEMA
                or state.get("scope_id") != self.scope_id
                or state.get("binding") != self.binding
                or state.get("backend") != self.backend
            ):
                raise ValueError("Conversation checkpoint belongs to a different run or Agent")
            if state.get("status") != "ready":
                raise ValueError("Previous session outcome is uncertain; inspect before resuming")
            if attempt_id in state.get("attempts", []):
                raise ValueError("Attempt was already dispatched; refusing a duplicate turn")
            sequence = state["sequence"] + 1
            token = hashlib.sha256((self.scope_id + "\0" + attempt_id).encode()).hexdigest()
            receipt = self.root / "receipts" / (token + ".json")
            if receipt.exists() or receipt.is_symlink():
                raise ValueError("A receipt already exists for this attempt")
            turn = dict(
                schema=SCHEMA,
                scope_id=self.scope_id,
                binding=self.binding,
                backend=self.backend,
                attempt_id=attempt_id,
                parent_snapshot=parent_snapshot,
                sequence=sequence,
                previous_session_id=state.get("native_session_id"),
                receipt_path=str(receipt),
                started_at=time.time(),
            )
            write_json(self.state_file, {**state, "status": "active", "active_turn": turn})
            lease = SessionLease(self, state, turn)
            try:
                yield lease
            except BaseException:
                lease.finish(success=False)
                raise
            else:
                lease.finish(success=True)


class SessionLease:
    def __init__(self, manager: SessionManager, state: dict, turn: dict):
        self.manager, self.state, self.turn = manager, state, turn
        self.receipt = None
        self.finished = False

    def load_receipt(self) -> dict | None:
        path = Path(self.turn["receipt_path"])
        if not path.exists():
            return None
        value = read_json(path)
        for key in ("schema", "scope_id", "binding", "backend", "attempt_id", "sequence"):
            if value.get(key) != self.turn[key]:
                raise ValueError("Session receipt identity differs from the active turn")
        return value

    def validate_delivery(self) -> dict:
        receipt = self.load_receipt()
        if (
            not receipt
            or receipt.get("status") != "completed"
            or receipt.get("safe_to_resume") is not True
        ):
            raise ValueError("Agent delivery has no verified stopped-session receipt")
        session = receipt.get("native_session_id")
        previous = self.turn["previous_session_id"]
        if (
            not isinstance(session, str)
            or not session
            or (previous is not None and session != previous)
        ):
            raise ValueError("Agent did not resume the expected native conversation")
        self.receipt = receipt
        return receipt

    def finish(self, *, success: bool) -> None:
        if self.finished:
            return
        try:
            receipt = self.receipt or self.load_receipt()
        except (ValueError, OSError, json.JSONDecodeError):
            receipt = None
        previous = self.turn["previous_session_id"]
        session = receipt.get("native_session_id") if receipt else None
        session_valid = (
            isinstance(session, str) and bool(session) and (previous is None or previous == session)
        )
        safe_pre_dispatch = bool(
            receipt and receipt.get("dispatched") is False and receipt.get("safe_to_resume") is True
        )
        safe_stopped = bool(receipt and receipt.get("safe_to_resume") is True and session_valid)
        invalid_success = success and not (
            receipt and receipt.get("status") == "completed" and safe_stopped
        )
        if invalid_success:
            success = False
        ready = safe_stopped or safe_pre_dispatch
        state = dict(self.state)
        state["attempts"] = [*state.get("attempts", []), self.turn["attempt_id"]]
        state["status"] = "ready" if ready else "blocked"
        if safe_stopped:
            state["native_session_id"] = session
            state["sequence"] = self.turn["sequence"]
        state["last_turn"] = dict(
            attempt_id=self.turn["attempt_id"],
            parent_snapshot=self.turn["parent_snapshot"],
            status="completed" if success else "failed",
            safe_to_resume=ready,
            receipt_path=self.turn["receipt_path"] if receipt else None,
        )
        write_json(self.manager.state_file, state)
        self.finished = True
        if invalid_success:
            raise ValueError("Successful mutation lacks a valid session receipt")
        if not success and receipt and receipt.get("status") == "completed":
            # The outer Scope/import failed. The session may be safe to resume,
            # but this attempt still failed; CO-RSI owns the candidate decision.
            return
