# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Public run entrypoints retain logs while formal records stay idempotent."""

import json

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.runtime import implementation
from tests.support.kernel_runtime import make_kernel
from tests.support.recipe import make_config, resolve


def test_retry_once_then_resume_preserves_results_and_execution_facts(tmp_path):
    kernel, root = make_kernel(tmp_path)
    kernel.operators["diagnose"].update(
        module="tests.support.logging_components", name="RetryOnceOperators"
    )
    kernel.config["operators"]["diagnose"] = implementation(
        kernel.operators["diagnose"], "diagnose"
    )
    first = kernel.run(root)
    calls = (tmp_path / "ops.log").read_text()
    assert calls.count("diagnose-failed") == 1
    assert len(first["versions"]) == 2
    records = kernel.archive.query()
    recovery = [record for record in records if "recovery:" in record["event"]["record_id"]]
    assert len(recovery) == 1
    count = len(records)
    assert kernel.run(root) == first
    assert (tmp_path / "ops.log").read_text() == calls
    assert len(kernel.archive.query()) == count
    events = [
        json.loads(line) for line in (tmp_path / "run/logs/runtime.log").read_text().splitlines()
    ]
    assert any(event["event"] == "stage_retry" for event in events)
    assert sum(event["event"] == "run_entered" for event in events) == 2
    result_facts = [kernel.journal.get(f"attempt-0:diagnose:execution:{i}") for i in range(2)]
    assert all(fact and fact["execution"]["returncode"] == 0 for fact in result_facts)


def test_public_preparation_resume_uses_same_log_after_cwd_change(tmp_path, monkeypatch):
    recipe = resolve(make_config(tmp_path), tmp_path)
    directory = tmp_path / "run"
    with create_run(recipe, run_dir=directory) as run:
        identity = run.run_id
        first_root = run.root_id
    path = directory / "logs/runtime.log"
    old = path.read_bytes()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    with resume_run(directory) as run:
        assert run.run_id == identity and run.root_id == first_root
    assert path.read_bytes().startswith(old)
    assert not (elsewhere / "logs").exists()
    events = [json.loads(line) for line in path.read_text().splitlines()]
    assert any(event["event"] == "preparation_reused" for event in events)
