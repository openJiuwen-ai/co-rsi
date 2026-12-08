# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Load-aware single/batch dispatch and isolation without executing NPU jobs."""

import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

from adapters.benchmarks.cannbench.benchmark import _eval_config, _grading_identity
from adapters.benchmarks.cannbench.device_selection import (
    dispatch_plan,
    isolated_command,
    normalize,
    parse_status,
    selected_config,
)
from corsi.contracts.benchmark import AdapterError

TABLE = """
| 0 | Ascend950DT | OK | 500 60 0 / 0 |
|   |             | NA | 90 0 / 0 79000 / 86016 |
| 1 | Ascend950DT | OK | 500 60 0 / 0 |
|   |             | NA | 20 0 / 0 70000 / 86016 |
| 2 | Ascend950DT | OK | 500 60 0 / 0 |
|   |             | NA | 20 0 / 0 60000 / 86016 |
| 3 | Ascend950DT | ERROR | 500 60 0 / 0 |
|   |             | NA | 0 0 / 0 0 / 86016 |
| 0 | 12345 | VLLMWorker_TP | 75000 |
"""


def config(devices="auto"):
    return dict(
        kind="local",
        device="6",
        device_selection=normalize(dict(policy="least_busy", devices=devices)),
    )


def test_parse_real_table_shape_ignores_processes_and_unhealthy_cards():
    rows = parse_status(TABLE)
    assert [r["device"] for r in rows] == ["0", "1", "2"]
    assert rows[2]["free_memory_mb"] == 26016
    with pytest.raises(AdapterError):
        parse_status("unknown NPU output")


def test_batch_unique_cards_pairs_same_card_and_insufficient_cards_form_waves(monkeypatch):
    queries = []

    def query(*a, **kw):
        queries.append(1)
        return parse_status(TABLE)

    monkeypatch.setattr("adapters.benchmarks.cannbench.device_selection.query_status", query)
    requests = [
        dict(evaluation_id=f"{i}-{role}", dispatch_group=f"pair-{i}") for i in range(4) for role in ("parent", "child")
    ]
    values = dispatch_plan(config(), requests, timeout=10)
    assert len(queries) == 1
    assert [v["device"] for v in values[::2]] == ["2", "1", "0", "2"]
    assert [v["wave"] for v in values[::2]] == [0, 0, 0, 1]
    for a, b in zip(values[::2], values[1::2], strict=False):
        assert a["device"] == b["device"] and (a["phase"], b["phase"]) == (0, 1)
    for wave in (0, 1):
        devices = [v["device"] for v in values if v["wave"] == wave and v["phase"] == 0]
        assert len(devices) == len(set(devices))


def test_single_selection_pool_and_pinned_measurement(monkeypatch):
    monkeypatch.setattr(
        "adapters.benchmarks.cannbench.device_selection.query_status", lambda *a, **k: parse_status(TABLE)
    )
    benchmark = SimpleNamespace(config={"eval": config([0, 1])})
    chosen, receipt = selected_config(benchmark, timeout=10)
    assert chosen["device"] == receipt["device"] == "1"
    assert benchmark.config["eval"]["device"] == "6"
    benchmark.evaluation_dispatch = {"device": "0", "wave": 0, "phase": 1}
    assert selected_config(benchmark, timeout=10)[0]["device"] == "0"
    benchmark.evaluation_dispatch = {"device": "2"}
    with pytest.raises(AdapterError):
        selected_config(benchmark, timeout=10)
    with pytest.raises(AdapterError):
        dispatch_plan(config([7]), [dict(evaluation_id="a")], timeout=10)


def test_private_installations_remove_only_known_global_grading_lock():
    text = isolated_command(
        ("source sdk.sh && flock -w 30 /srv/evaluation.lock bash scripts/run_evaluation.sh --device-id 2"),
        {"project": "/tmp/job/project"},
    )
    assert "flock" not in text
    assert "--system-site-packages" in text and ".corsi-eval-venv/bin/activate" in text
    assert "ASCEND_OPP_PATH=" in text and "unset ASCEND_CUSTOM_OPP_PATH" in text
    assert "bash scripts/run_evaluation.sh --device-id 2" in text


def test_policy_is_frozen_and_legacy_config_unchanged():
    fixed = _eval_config(dict(command="unused", device="6"), "official")
    assert "device_selection" not in fixed
    dynamic = _eval_config(
        dict(
            command="bash scripts/run_evaluation.sh --device-id {device}",
            device_selection=dict(policy="least_busy", devices=[0, 1]),
        ),
        "official",
    )
    assert _grading_identity(dict(mode="official", eval=dynamic))["device_selection"]["devices"] == ["0", "1"]
    for devices in ([], [1, 1], [True], ["../0"]):
        with pytest.raises(ValueError):
            normalize(dict(policy="least_busy", devices=devices))


def test_opp_installations_use_independent_vendor_directories(tmp_path):
    from adapters.benchmarks.cannbench.device_selection import _OPP_SETUP

    sdk = tmp_path / "sdk-opp"
    (sdk / "vendors").mkdir(parents=True)
    (sdk / "version.info").write_text("sdk-version")
    (sdk / "vendors/original").write_text("unchanged")
    env = dict(os.environ, ASCEND_OPP_PATH=str(sdk))
    first, second = tmp_path / "job-a", tmp_path / "job-b"
    for path in (first, second):
        subprocess.run([sys.executable, "-c", _OPP_SETUP, str(path)], env=env, check=True, capture_output=True)
        assert (path / "version.info").read_text() == "sdk-version"
        assert not (path / "vendors").is_symlink()
    (first / "vendors/custom").write_text("candidate-a")
    assert not (second / "vendors/custom").exists()
    assert (sdk / "vendors/original").read_text() == "unchanged"
