# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Minimal contract and platform-mailbox tests; no server or hardware use."""

import json
import os
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

import pytest

from corsi.adapters.benchmarks.cannbench.experiment import public_result, sandbox_argv
from corsi.adapters.benchmarks.cannbench.experiment_runner import project_samples
from corsi.adapters.benchmarks.cannbench.profiling import validate_request


def test_isolated_runner_numeric_contract_and_sandbox_policy(tmp_path):
    from corsi.adapters.benchmarks.cannbench import experiment_runner

    manifest = dict(
        schema_version=1,
        hypothesis="Isolated paired stages",
        metrics={"baseline.total": "cycles", "candidate.total": "cycles"},
    )
    project = tmp_path / "probe"
    project.mkdir()
    (project / "experiment.json").write_text(json.dumps(manifest))
    (project / "build.sh").write_text("#!/bin/sh\nexit 0\n")
    (project / "run.py").write_text("""calls=0
def run(device):
    global calls
    calls+=1
    assert device==0
    return {"passed": calls!=2, "metrics":{"baseline.total":calls*10,"candidate.total":calls*5}}
""")
    output = tmp_path / "result.json"
    subprocess.run(
        [sys.executable, experiment_runner.__file__, str(project), str(output), "0"], check=True
    )
    value = json.loads(output.read_text())
    value["stdout"] = "PRIVATE SERVER LOG"
    result = public_result(value, manifest)
    assert result["verdict"] == "FAIL" and result["metrics"][0]["median"] == 30
    assert result["metrics"][1]["median"] == 15
    assert result["provenance"] == "agent_authored_microprobe" and "stdout" not in result
    assert result["repeat"] == 3 and result["warmup"] == 1
    with pytest.raises(ValueError):
        project_samples(
            [dict(passed=True, metrics={"baseline.total": float("nan"), "candidate.total": 1})] * 3,
            manifest,
        )
    for request in (
        dict(kind="experiment", experiment="../escape"),
        dict(kind="experiment", experiment="ok", command="ssh"),
    ):
        with pytest.raises(ValueError):
            validate_request(request, {})
    argv = sandbox_argv(
        "approved-image:local",
        "/nonce/project",
        "/nonce/tools",
        "/nonce/output",
        "6",
        "corsi-probe-test",
    )
    assert {
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--user=10001:10001",
        "--pull=never",
    } <= set(argv)
    assert "--device=/dev/davinci6" in argv and not any(
        "docker.sock" in a or "/root" in a for a in argv
    )
    actual = sandbox_argv(
        "approved-image:local",
        "/nonce/project",
        "/nonce/tools",
        "/nonce/output",
        "6",
        "corsi-probe-test",
        devices=["/dev/davinci6", "/dev/davinci_manager", "/dev/hisi_hdc"],
        groups=[1000],
    )
    assert "--device=/dev/devmm_svm" not in actual and "--group-add=1000" in actual
    with pytest.raises(ValueError):
        sandbox_argv(
            "approved-image:local",
            "/nonce/project",
            "/nonce/tools",
            "/nonce/output",
            "6",
            "corsi-probe-test",
            devices=["/dev/davinci6", "/dev/davinci_manager", "/dev/mem"],
        )


@pytest.mark.skipif(os.name != "posix", reason="Platform uses POSIX")
def test_real_client_experiment_mailbox_preserves_parent_and_budget(tmp_path, monkeypatch):
    from corsi.adapters.benchmarks.cannbench.probe_service import ProfileService
    from corsi.adapters.benchmarks.cannbench.probe_mailbox import ProfileMailbox as _ProfileMailbox
    from corsi.adapters.benchmarks.cannbench.product import CannBenchProductBenchmark
    from tests.support.cannbench_product import inputs

    dataset, source, _ = inputs(tmp_path)
    root = tmp_path / "session"
    workspace, state = root / "workspace", root / "state"
    workspace.mkdir(parents=True)
    state.mkdir()
    (workspace / "project").mkdir()
    (workspace / "project/source.cpp").write_text("original source")
    original = {"project/source.cpp": b"original source", "delivery.json": b'{"status":"initial"}'}
    (workspace / "delivery.json").write_bytes(original["delivery.json"])
    candidate = SimpleNamespace(
        list_paths=lambda: tuple(original),
        read_bytes=lambda p: original[p],
        access=lambda p: "editable" if p == "delivery.json" else "readonly",
    )
    records, measured = [], []
    from corsi.kernel.execution.worker_model import WorkerArtifacts

    worker = tmp_path / "worker"
    worker.mkdir()
    persisted = WorkerArtifacts(worker)

    def record(name, value):
        persisted(name, value)
        records.append((name, value))

    ctx = SimpleNamespace(call_id="test", record=record)
    config = CannBenchProductBenchmark.normalize_config(
        dict(
            dataset_root=str(dataset),
            operators=["level1/exp"],
            train=1,
            gate=1,
            mode="official",
            eval=dict(command="bash scripts/run_evaluation.sh", device="6", timeout=30),
            profiling=dict(max_calls=3),
        ),
        base_dir=None,
    )
    uid = 10001 if os.getuid() == 0 else None
    pytest_root = tmp_path.parent.parent
    if (
        uid is not None
        and pytest_root.name.startswith("pytest-of-")
        and pytest_root.stat().st_uid == os.getuid()
    ):
        # Pytest's private ancestor must be traversable by this fixture's client.
        pytest_root.chmod((pytest_root.stat().st_mode & 0o7777) | 0o011)
    for directory in (tmp_path.parent, tmp_path):
        directory.chmod(0o755)
    root.chmod(0o711)
    service = ProfileService(
        workspace, state, candidate, ctx, config, timeout=30, uid=uid, max_bytes=4096
    )
    mailbox = _ProfileMailbox(service, state, uid)
    (workspace / "delivery.json").write_text('{"status":"implemented"}')
    probe = service.experiments / "copy_probe"
    probe.mkdir()
    manifest = dict(
        schema_version=1, hypothesis="internal copy cycle timing", metrics={"copy_in": "cycles"}
    )
    (probe / "experiment.json").write_text(json.dumps(manifest))
    (probe / "build.sh").write_text("build minimal extension")
    (probe / "run.py").write_text("own minimal kernel runner")

    def execute(bundle, spec, *, timeout):
        from corsi.adapters.shared.project_bundle import unpack

        frozen = unpack(bundle, tmp_path / "captured")
        assert (frozen / "run.py").read_text() == "own minimal kernel runner"
        assert not (frozen / "project/source.cpp").exists()
        measured.append(spec)
        return public_result(
            project_samples([dict(passed=True, metrics={"copy_in": n}) for n in (2, 4, 6)], spec),
            spec,
        )

    monkeypatch.setattr(service.benchmark, "measure_experiment", execute)
    done = threading.Event()

    def poll():
        while not done.is_set():
            mailbox(None)
            time.sleep(0.01)

    thread = threading.Thread(target=poll)
    old_umask = os.umask(0o077)
    thread.start()
    try:
        command = [sys.executable, str(mailbox.root / "probe.py"), "--experiment", "copy_probe"]
        if uid is not None:
            command = ["setpriv", "--reuid=10001", "--regid=10001", "--clear-groups", *command]
        first = json.loads(subprocess.check_output(command, text=True))
        second = service.query(
            dict(kind="experiment", experiment="inline_probe"),
            experiment_files={p.name: p.read_text() for p in probe.iterdir()},
        )
        assert first["metrics"][0]["median"] == 4 and second == first and len(measured) == 1
        assert not service.query(dict(kind="experiment", experiment="../../private"))["available"]
        denied = service.query(dict(kind="experiment", experiment="copy_probe"))
        assert denied["reason"] == "probe_call_budget_exhausted"
        assert (workspace / "project/source.cpp").read_bytes() == original["project/source.cpp"]
        assert len([r for k, r in records if k.startswith("profiling-experiment-source-")]) == 1
        assert len([r for k, r in records if k.startswith("profiling-probe-")]) == 4
        assert len(list((worker / "artifacts").glob("profiling-probe-*.json"))) == 4
    finally:
        done.set()
        thread.join(timeout=2)
        os.umask(old_umask)

