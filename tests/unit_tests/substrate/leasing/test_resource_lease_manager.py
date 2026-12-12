# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""P1-1 tests for SqliteResourceLeaseManager, ResourceProbe SPI, wild avoidance, and VerifyingRelease."""

from __future__ import annotations

import threading
from pathlib import Path

import pytest

from corsi.adapters.shared.resource_probes import AscendNpuProbe, NvidiaGpuProbe
from corsi.kernel.scheduling import InfeasibleRequestError
from corsi.substrate.leasing import (
    ProbeError,
    ResourceBusyError,
    ResourceRequest,
    SqliteLedger,
    SqliteResourceLeaseManager,
)

NPU_SMI_MIXED = """
| 0 | Ascend950DT | OK | 500 60 0 / 0 |
|   |             | NA | 90 0 / 0 79000 / 86016 |
| 1 | Ascend950DT | OK | 500 60 0 / 0 |
|   |             | NA | 25 0 / 0 20000 / 86016 |
| 2 | Ascend950DT | OK | 500 60 0 / 0 |
|   |             | NA | 0 0 / 0 100 / 86016 |
| 3 | Ascend950DT | OK | 500 60 0 / 0 |
|   |             | NA | 0 0 / 0 200 / 86016 |
| 0 | 11111 | VLLMWorker_TP | 75000 |
| 1 | 22222 | manual_debug | 19000 |
"""

NVIDIA_GPU_CSV = """
0, NVIDIA A100, GPU-0000, 1, 100, 40960
1, NVIDIA A100, GPU-1111, 80, 32000, 40960
"""
NVIDIA_APPS_CSV = """
GPU-1111, 44444, 31000
"""


class FakeClock:
    def __init__(self, initial: float = 0.0) -> None:
        self.now = initial

    def __call__(self) -> float:
        return self.now

    def advance(self, delta: float) -> float:
        self.now += delta
        return self.now


def test_ascend_and_nvidia_probes_classify_wild_processes_and_fail_closed() -> None:
    # UID 9999 -> foreign, same UID -> adopted
    my_uid = AscendNpuProbe()._current_uid
    probe = AscendNpuProbe(
        runner=lambda: NPU_SMI_MIXED,
        uid_lookup=lambda pid: 99999 if pid == 11111 else my_uid,
    )
    snaps = probe.inspect()
    assert [s.resource_id for s in snaps] == ["0", "1", "2", "3"]
    assert snaps[0].foreign_occupied is True and snaps[0].adopted_occupied is False
    assert snaps[1].adopted_occupied is True and snaps[1].foreign_occupied is False
    assert not snaps[2].foreign_occupied and not snaps[2].adopted_occupied

    # Fail-Closed on probe failure or corrupt output.
    broken_probe = AscendNpuProbe(runner=lambda: "corrupt output")
    with pytest.raises(ProbeError):
        broken_probe.inspect()

    def _boom() -> str:
        raise TimeoutError("npu-smi hung")

    with pytest.raises(ProbeError):
        AscendNpuProbe(runner=_boom).inspect()

    # NVIDIA probe parsing
    nv_probe = NvidiaGpuProbe(
        runner=lambda: (NVIDIA_GPU_CSV.strip(), NVIDIA_APPS_CSV.strip()),
        uid_lookup=lambda pid: 99999,
    )
    nv_snaps = nv_probe.inspect()
    assert len(nv_snaps) == 2
    assert nv_snaps[0].healthy and not nv_snaps[0].foreign_occupied
    assert nv_snaps[1].foreign_occupied is True


def test_two_concurrent_runs_avoid_wild_cards_with_zero_collisions(tmp_path: Path) -> None:
    db_path = tmp_path / "shared_npus.sqlite3"
    ledger_a = SqliteLedger(db_path)
    ledger_b = SqliteLedger(db_path)
    killed: list[int] = []

    my_uid = AscendNpuProbe()._current_uid
    probe = AscendNpuProbe(
        runner=lambda: NPU_SMI_MIXED,
        uid_lookup=lambda pid: 99999 if pid == 11111 else my_uid,
    )
    mgr_a = SqliteResourceLeaseManager(ledger_a, probes={"ascend_npu": probe})
    mgr_b = SqliteResourceLeaseManager(ledger_b, probes={"ascend_npu": probe})

    # Two independent runs acquire from the same shared 4-card machine:
    # Cards 0 (foreign) and 1 (adopted) MUST be avoided; Runs A and B get 2 and 3 with 0 collisions!
    gen_a, cards_a = mgr_a.acquire("exec-a", "run-a", ResourceRequest(domain="ascend_npu", count=1), ttl_sec=60.0)
    gen_b, cards_b = mgr_b.acquire("exec-b", "run-b", ResourceRequest(domain="ascend_npu", count=1), ttl_sec=60.0)
    assert set(cards_a).isdisjoint(set(cards_b))
    assert set(cards_a) | set(cards_b) == {"2", "3"}
    assert killed == []

    # Third concurrent request finds all free cards occupied -> ResourceBusyError!
    with pytest.raises(ResourceBusyError):
        mgr_a.acquire("exec-c", "run-c", ResourceRequest(domain="ascend_npu", count=1), ttl_sec=60.0)

    # Requesting more than total eligible cards (even including wild) or infeasible count fails fast.
    with pytest.raises(InfeasibleRequestError):
        mgr_a.acquire("exec-d", "run-d", ResourceRequest(domain="ascend_npu", count=5), ttl_sec=60.0)

    ledger_a.close()
    ledger_b.close()


def test_verifying_release_waits_for_delayed_memory_drop_and_quarantines_on_timeout(tmp_path: Path) -> None:
    clock = FakeClock(0.0)
    ledger = SqliteLedger(tmp_path / "verify.sqlite3")

    poll_state = {"calls": 0}
    IDLE_TABLE = """
    | 0 | Ascend950DT | OK | 500 60 0 / 0 |
    |   |             | NA | 0 0 / 0 100 / 86016 |
    """
    DELAYED_TABLE = """
    | 0 | Ascend950DT | OK | 500 60 0 / 0 |
    |   |             | NA | 45 0 / 0 18000 / 86016 |
    """

    def dynamic_smi() -> str:
        poll_state["calls"] += 1
        # Call 1: initial acquire (idle). Calls 2..4: delayed VRAM release. Call 5+: idle again!
        if poll_state["calls"] in (2, 3, 4):
            return DELAYED_TABLE
        return IDLE_TABLE

    probe = AscendNpuProbe(runner=dynamic_smi)
    mgr = SqliteResourceLeaseManager(
        ledger,
        probes={"ascend_npu": probe},
        clock=clock,
        sleep=lambda dt: clock.advance(dt),
    )

    gen, cards = mgr.acquire("exec-1", "owner-1", ResourceRequest(domain="ascend_npu", count=1), ttl_sec=60.0)
    assert cards == ("0",)

    # Release succeeds ONLY after poll 4 sees VRAM return to idle baseline.
    released = mgr.release_after_verify(
        "exec-1",
        "owner-1",
        gen,
        probe,
        teardown_timeout_sec=5.0,
        poll_interval_sec=0.5,
    )
    assert released is True
    assert poll_state["calls"] == 5

    # Now simulate stuck driver memory -> teardown_timeout triggers Quarantine!
    gen2, _ = mgr.acquire("exec-2", "owner-2", ResourceRequest(domain="ascend_npu", count=1), ttl_sec=60.0)
    stuck_probe = AscendNpuProbe(runner=lambda: DELAYED_TABLE)
    released2 = mgr.release_after_verify(
        "exec-2",
        "owner-2",
        gen2,
        stuck_probe,
        teardown_timeout_sec=1.0,
        poll_interval_sec=0.4,
    )
    assert released2 is False
    leases = mgr.list_leases("ascend_npu")
    assert leases[0]["state"] == "quarantined"

    # Quarantined card cannot be acquired by subsequent jobs!
    with pytest.raises(InfeasibleRequestError):
        mgr.acquire("exec-3", "owner-3", ResourceRequest(domain="ascend_npu", count=1), ttl_sec=60.0)
    ledger.close()


def test_affinity_group_pins_parent_and_child_to_same_resource(tmp_path: Path) -> None:
    ledger = SqliteLedger(tmp_path / "affinity.sqlite3")
    TWO_IDLE = """
    | 0 | Ascend950DT | OK | 500 60 0 / 0 |
    |   |             | NA | 0 0 / 0 100 / 86016 |
    | 1 | Ascend950DT | OK | 500 60 0 / 0 |
    |   |             | NA | 0 0 / 0 500 / 86016 |
    """
    probe = AscendNpuProbe(runner=lambda: TWO_IDLE)
    mgr = SqliteResourceLeaseManager(ledger, probes={"ascend_npu": probe})

    req_parent = ResourceRequest(domain="ascend_npu", count=1, affinity_group="pair-0")
    gen1, cards1 = mgr.acquire("parent-eval", "owner-1", req_parent, ttl_sec=60.0)
    assert cards1 == ("0",)  # least memory used

    # Child in same affinity_group cannot drift to card 1 while card 0 is still leased.
    req_child = ResourceRequest(domain="ascend_npu", count=1, affinity_group="pair-0")
    with pytest.raises(ResourceBusyError):
        mgr.acquire("child-eval", "owner-1", req_child, ttl_sec=60.0)

    assert mgr.release_after_verify("parent-eval", "owner-1", gen1, probe) is True
    gen2, cards2 = mgr.acquire("child-eval", "owner-1", req_child, ttl_sec=60.0)
    assert cards2 == ("0",)
    assert mgr.release_after_verify("child-eval", "owner-1", gen2, probe) is True
    ledger.close()


def test_expired_verifying_release_and_draining_leases_recover_or_quarantine(tmp_path: Path) -> None:
    ledger = SqliteLedger(tmp_path / "expired_teardown.sqlite3")
    IDLE_ONE = """
    | 0 | Ascend950DT | OK | 500 60 0 / 0 |
    |   |             | NA | 0 0 / 0 100 / 86016 |
    """
    DIRTY_ONE = """
    | 0 | Ascend950DT | OK | 500 60 0 / 0 |
    |   |             | NA | 50 0 / 0 24000 / 86016 |
    """
    state = {"output": IDLE_ONE}
    probe = AscendNpuProbe(runner=lambda: state["output"])
    mgr = SqliteResourceLeaseManager(ledger, probes={"ascend_npu": probe})

    gen1, cards1 = mgr.acquire(
        "exec-crash-1", "owner-1", ResourceRequest(domain="ascend_npu", count=1), ttl_sec=5.0, now=100.0
    )
    assert cards1 == ("0",)
    # Simulate a crash mid-teardown leaving the row stuck in verifying_release after lease expiration.
    with ledger.immediate_tx() as conn:
        conn.execute(
            "UPDATE resource_leases SET state = 'verifying_release' WHERE domain = 'ascend_npu' AND resource_id = '0'"
        )

    gen2, cards2 = mgr.acquire(
        "exec-2", "owner-2", ResourceRequest(domain="ascend_npu", count=1), ttl_sec=5.0, now=110.0
    )
    assert cards2 == ("0",)
    assert gen2 > gen1

    # Now simulate an expired draining lease where hardware is still dirty -> must quarantine!
    with ledger.immediate_tx() as conn:
        conn.execute(
            "UPDATE resource_leases SET state = 'draining' WHERE domain = 'ascend_npu' AND resource_id = '0'"
        )
    state["output"] = DIRTY_ONE
    with pytest.raises(InfeasibleRequestError):
        mgr.acquire("exec-3", "owner-3", ResourceRequest(domain="ascend_npu", count=1), ttl_sec=5.0, now=120.0)
    leases = mgr.list_leases("ascend_npu")
    assert leases[0]["state"] == "quarantined"
    assert leases[0]["quarantine_reason"] == "lease_expired_unclean"
    ledger.close()


def test_slow_probe_verify_released_does_not_block_concurrent_ledger_writes(tmp_path: Path) -> None:
    ledger = SqliteLedger(tmp_path / "nonblocking.sqlite3")
    entered_verify = threading.Event()
    release_verify = threading.Event()
    verify_calls: list[str] = []

    class SlowVerifyProbe:
        domain = "ascend_npu"

        def inspect(self, allowed_ids=None):
            return [
                type("Snap", (), {
                    "resource_id": "0",
                    "healthy": True,
                    "used_ratio": 0.0,
                    "free_memory_mb": 86000.0,
                    "total_memory_mb": 86016.0,
                    "active_pids": (),
                    "foreign_occupied": False,
                    "adopted_occupied": False,
                    "host_id": "local",
                    "device_type": "Ascend950DT",
                })()
            ]

        def verify_released(self, resource_id: str, expected_pids) -> bool:
            verify_calls.append(resource_id)
            entered_verify.set()
            assert release_verify.wait(timeout=5.0), "Timed out waiting for concurrent write test"
            return True

    mgr = SqliteResourceLeaseManager(ledger, probes={"ascend_npu": SlowVerifyProbe()})
    mgr.acquire("exec-1", "owner-1", ResourceRequest(domain="ascend_npu", count=1), ttl_sec=5.0, now=100.0)

    result_box: dict[str, object] = {}

    def _acquire_expired() -> None:
        try:
            result_box["acquired"] = mgr.acquire(
                "exec-2", "owner-2", ResourceRequest(domain="ascend_npu", count=1), ttl_sec=10.0, now=110.0
            )
        except BaseException as exc:
            result_box["error"] = exc

    worker = threading.Thread(target=_acquire_expired)
    worker.start()
    assert entered_verify.wait(timeout=2.0)

    # While verify_released is blocked inside acquire(), concurrent SQLite ledger writes must succeed immediately.
    ledger.enqueue_execution("concurrent-exec", "run-concurrent", now=111.0)
    cgen = ledger.claim_execution("concurrent-exec", "worker-concurrent", ttl_sec=30.0, now=111.0)
    ledger.transition_execution("concurrent-exec", "worker-concurrent", cgen, state="Running", now=112.0)

    release_verify.set()
    worker.join(timeout=5.0)
    assert "error" not in result_box
    assert result_box["acquired"][1] == ("0",)
    assert verify_calls == ["0"]
    assert ledger.get_execution("concurrent-exec")["state"] == "Running"
    ledger.close()


def test_ascend_multichip_processes_unhealthy_card_and_nvidia_blank_lines() -> None:
    NPU_MULTICHIP_AND_UNHEALTHY = """
    | 0 | Ascend910B | OK  | 500 45 0 / 0 |
    |   |            | NA  | 12 0 / 0 1200 / 65536 |
    | 1 | Ascend910B | ERR | 500 45 0 / 0 |
    |   |            | NA  | 0 0 / 0 100 / 65536 |
    | 0   0 | 55555 | python3 | 1100 |
    | 0   1 | 66666 | python3 | 100 |
    """
    my_uid = AscendNpuProbe()._current_uid
    probe = AscendNpuProbe(
        runner=lambda: NPU_MULTICHIP_AND_UNHEALTHY,
        uid_lookup=lambda pid: 99999 if pid == 55555 else my_uid,
    )
    snaps = {s.resource_id: s for s in probe.inspect()}
    assert set(snaps) == {"0", "1"}
    assert snaps["0"].healthy is True
    assert snaps["0"].active_pids == (55555, 66666)
    assert snaps["0"].foreign_occupied is True
    assert snaps["0"].adopted_occupied is True

    # Unhealthy card must keep used_ratio=1.0, free_memory_mb=0.0 instead of being overwritten by NA row.
    assert snaps["1"].healthy is False
    assert snaps["1"].used_ratio == 1.0
    assert snaps["1"].free_memory_mb == 0.0
    assert snaps["1"].total_memory_mb == 0.0

    # NvidiaGpuProbe skips blank lines in gpu_csv without raising ProbeError.
    NVIDIA_WITH_BLANKS = "\n0, NVIDIA A100, GPU-0000, 1, 100, 40960\n\n1, NVIDIA A100, GPU-1111, 0, 0, 40960\n\n"
    nv_probe = NvidiaGpuProbe(runner=lambda: (NVIDIA_WITH_BLANKS, "\n"))
    nv_snaps = nv_probe.inspect()
    assert [s.resource_id for s in nv_snaps] == ["0", "1"]


def test_unbind_affinity_group_recovers_after_pinned_card_quarantine(tmp_path: Path) -> None:
    ledger = SqliteLedger(tmp_path / "unbind.sqlite3")
    TWO_IDLE = """
    | 0 | Ascend950DT | OK | 500 60 0 / 0 |
    |   |             | NA | 0 0 / 0 100 / 86016 |
    | 1 | Ascend950DT | OK | 500 60 0 / 0 |
    |   |             | NA | 0 0 / 0 500 / 86016 |
    """
    probe = AscendNpuProbe(runner=lambda: TWO_IDLE)
    mgr = SqliteResourceLeaseManager(ledger, probes={"ascend_npu": probe})

    req = ResourceRequest(domain="ascend_npu", count=1, affinity_group="pair-recover")
    gen1, cards1 = mgr.acquire("parent-1", "owner-1", req, ttl_sec=60.0)
    assert cards1 == ("0",)
    assert mgr.release_after_verify("parent-1", "owner-1", gen1, probe) is True

    # Card 0 is quarantined; pinned child fails with InfeasibleRequestError until unbound.
    mgr.quarantine("ascend_npu", "0", "hardware_ecc_fault")
    with pytest.raises(InfeasibleRequestError):
        mgr.acquire("child-1", "owner-1", req, ttl_sec=60.0)

    assert mgr.unbind_affinity_group("ascend_npu", "pair-recover") is True
    assert mgr.unbind_affinity_group("ascend_npu", "pair-recover") is False

    gen2, cards2 = mgr.acquire("child-1", "owner-1", req, ttl_sec=60.0)
    assert cards2 == ("1",)
    assert mgr.release_after_verify("child-1", "owner-1", gen2, probe) is True
    ledger.close()


def test_concurrent_renew_not_clobbered_during_slow_acquire_verify(tmp_path: Path) -> None:
    ledger = SqliteLedger(tmp_path / "cas_renew.sqlite3")
    entered_verify = threading.Event()
    release_verify = threading.Event()

    class SlowVerifyProbe:
        domain = "ascend_npu"

        def inspect(self, allowed_ids=None):
            return [
                type("Snap", (), {
                    "resource_id": "0",
                    "healthy": True,
                    "used_ratio": 0.0,
                    "free_memory_mb": 86000.0,
                    "total_memory_mb": 86016.0,
                    "active_pids": (),
                    "foreign_occupied": False,
                    "adopted_occupied": False,
                    "host_id": "local",
                    "device_type": "Ascend950DT",
                })()
            ]

        def verify_released(self, resource_id: str, expected_pids) -> bool:
            entered_verify.set()
            assert release_verify.wait(timeout=5.0)
            return True

    mgr = SqliteResourceLeaseManager(ledger, probes={"ascend_npu": SlowVerifyProbe()})
    gen1, _ = mgr.acquire("exec-1", "owner-1", ResourceRequest(domain="ascend_npu", count=1), ttl_sec=5.0, now=100.0)

    errors: list[BaseException] = []

    def _contend() -> None:
        try:
            mgr.acquire("exec-2", "owner-2", ResourceRequest(domain="ascend_npu", count=1), ttl_sec=10.0, now=110.0)
        except BaseException as exc:
            errors.append(exc)

    worker = threading.Thread(target=_contend)
    worker.start()
    assert entered_verify.wait(timeout=2.0)

    # Owner 1 renews its lease while exec-2 is running probe.verify_released outside the tx.
    mgr.renew("exec-1", "owner-1", gen1, ttl_sec=60.0, now=111.0)
    release_verify.set()
    worker.join(timeout=5.0)

    assert len(errors) == 1 and isinstance(errors[0], ResourceBusyError)
    leases = mgr.list_leases("ascend_npu")
    assert leases[0]["state"] == "leased"
    assert leases[0]["execution_id"] == "exec-1"
    assert leases[0]["lease_generation"] == gen1
    ledger.close()
