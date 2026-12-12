# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Unit tests for ExecutionDriver SPI, ExecutionHandle, and P2 reservation env helpers."""

from __future__ import annotations

import pytest

from corsi.substrate.execution import (
    ExecutionDriver,
    ExecutionHandle,
    inject_p2_reservation_env,
)


def test_inject_p2_reservation_env() -> None:
    env: dict[str, str] = {"EXISTING": "1"}
    returned = inject_p2_reservation_env(
        {"checkpoint_dir": "/tmp/ckpt-run", "attempt": 3},
        env,
    )
    assert returned is env
    assert env == {
        "EXISTING": "1",
        "CORSI_CHECKPOINT_DIR": "/tmp/ckpt-run",
        "CORSI_ATTEMPT": "3",
    }

    # Blank/whitespace checkpoint_dir and None attempt must not inject vars; attempt=0 is preserved.
    env_blank: dict[str, str] = {}
    inject_p2_reservation_env({"checkpoint_dir": "   ", "attempt": None}, env_blank)
    assert env_blank == {}

    env_zero: dict[str, str] = {}
    inject_p2_reservation_env({"checkpoint_dir": 123, "attempt": 0}, env_zero)
    assert env_zero == {"CORSI_ATTEMPT": "0"}


def test_execution_handle_contract_is_immutable() -> None:
    handle = ExecutionHandle(
        execution_id="exec-1",
        driver_type="local_process",
        lease_generation=2,
        remote_ref="pgid:1234",
    )
    assert handle.metadata == {}
    with pytest.raises(AttributeError):
        handle.lease_generation = 3  # type: ignore[misc]


def test_execution_driver_protocol_surface() -> None:
    class _StubDriver:
        def launch(self, spec):
            return ExecutionHandle("exec-1", "sandbox", 1, "sbx-1")

        def poll(self, handle):
            return {"alive": False, "status": "completed"}

        def is_alive(self, handle):
            return False

        def drain(self, handle, grace_sec):
            return None

        def force_kill(self, handle):
            return None

        def fetch_artifacts(self, handle, dest_dir):
            return {}

        def verify_clean(self, handle):
            return True

    stub: ExecutionDriver = _StubDriver()
    handle = stub.launch({"execution_id": "exec-1"})
    assert handle.driver_type == "sandbox"
    assert stub.poll(handle)["status"] == "completed"
    assert stub.is_alive(handle) is False
    assert stub.verify_clean(handle) is True
