# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Complete correctness and final-byte receipts with a local grader double."""
import json
from types import SimpleNamespace

import pytest

from corsi.adapters.benchmarks.cannbench import benchmark as grading
from corsi.adapters.benchmarks.cannbench.operator_probe import CANNPublicValidationSession
from corsi.adapters.benchmarks.cannbench.public_validation import check_report, validate_suite
from corsi.contracts.validation import InvalidOperatorOutput
from tests.adapters.benchmarks.cannbench.test_operator_probe import session
from corsi.adapters.shared.project_bundle import pack


def official_report():
    return dict(result_stage="correctness", contains_performance=False, operators=[dict(
        operator="Exp",rel_path="level1/exp",cases=[dict(case_id="level1/exp_1",status="success",accuracy={"passed":True})])])


@pytest.mark.parametrize("fault", [None,"missing","duplicate","wrong_operator","incorrect","exit","timeout","stage"])
def test_complete_correctness_requires_identity_coverage_and_success(fault):
    report = official_report()
    run = {"code":0,"timed_out":False}
    operator = report["operators"][0]
    if fault == "missing": operator["cases"] = []
    if fault == "duplicate": operator["cases"] *= 2
    if fault == "wrong_operator": operator["operator"] = "Other"
    if fault == "incorrect": operator["cases"][0]["accuracy"]["passed"] = False
    if fault == "exit": run["code"] = 1
    if fault == "timeout": run["timed_out"] = True
    if fault == "stage": report["result_stage"] = "compile"
    value = check_report(report, SimpleNamespace(public_input={"spec_dir":"level1/exp","official_name":"Exp"}),
                         {"level1/exp_1"}, run)
    assert (value["correctness_status"] == "passed") == (fault is None)
    assert "score" not in value


def test_public_suite_uses_official_no_perf_and_returns_failure_logs(session,monkeypatch):
    service, _, _ = session
    commands = []
    def execute(argv, **kw):
        commands.append(argv)
        reports = next((service.benchmark.directory/"grading-workspaces").iterdir())/"reports"
        (reports/"cann_correctness_eval_test.json").write_text(json.dumps(official_report()))
        return dict(code=0,timed_out=False,stdout="[staged_eval] stage 2/3: correctness",stderr="")
    monkeypatch.setattr(grading,"run",execute)
    value = validate_suite(service.benchmark,pack(service.workspace/"project"),timeout=30)
    assert value["correctness_status"] == "passed" and value["complete"]
    assert "--no-perf" in str(commands[0])
    assert value["public_feedback"]["cases"][0]["accuracy"]["passed"]
    assert "scores" not in value


def test_final_receipt_requires_full_suite_and_is_invalidated_by_source_edits(session,monkeypatch):
    service, delivered, records = session
    service.__class__ = CANNPublicValidationSession
    service.require_ablation = False
    monkeypatch.setattr(service.benchmark,"measure_probe", lambda *a,**k:dict(
        available=True,build_status="passed",correctness_status="passed"))
    service.query({"case_id":"1"})
    with pytest.raises(InvalidOperatorOutput,match="complete public"):
        service.validate_delivery(delivered)
    monkeypatch.setattr("corsi.adapters.benchmarks.cannbench.public_validation.validate_suite",
        lambda *a,**k: dict(available=True,complete=True,operator_matches=True,build_status="passed",correctness_status="passed"))
    receipt = service.query({"kind":"public_correctness"})
    assert receipt["delivery_source_sha256"]
    service.validate_delivery(delivered)
    assert records["implementation-public-validation"]["coverage"] == "complete-public-suite"
    with pytest.raises(InvalidOperatorOutput):
        service.validate_delivery(dict(delivered, **{"project/csrc/op_kernel/kernel.cpp":b"unverified"}))


def test_failed_public_build_preserves_public_diagnostics(session,monkeypatch):
    from corsi.substrate.evaluation.evaluator import AdapterError
    service, _, _ = session
    def fail(*args,**kwargs):
        raise AdapterError("Official evaluation compilation failed", facts={"public_feedback":{
            "compile_log":"kernel.cpp:7: error: unknown Foo", "evaluation":{"build_status":"failed"},
            "failure_log":{"stage":"compile","text":"unknown Foo","available":True}}})
    monkeypatch.setattr("corsi.adapters.benchmarks.cannbench.public_validation.validate_suite",fail)
    value = service.query({"kind":"public_correctness"})
    assert value["build_status"] == "failed"
    assert "kernel.cpp:7" in value["public_feedback"]["compile_log"]
    assert value["failure_log"]["stage"] == "compile"
    assert "delivery_source_sha256" not in value


@pytest.mark.skipif(__import__('os').name != 'posix' or __import__('os').getuid() != 0, reason='Root isolated staging')
def test_public_probe_accepts_registered_shared_context_and_reports_untrusted_links(session,monkeypatch):
    from corsi.adapters.workers.agentic.workspace import staging
    service,delivered,records=session
    service.__class__=CANNPublicValidationSession
    service.require_ablation=False
    measured=[]
    def validate(*args,**kwargs):
        measured.append(True)
        return dict(available=True,complete=True,operator_matches=True,build_status='passed',correctness_status='passed')
    monkeypatch.setattr('corsi.adapters.benchmarks.cannbench.public_validation.validate_suite',validate)
    with staging(service.original,service.max_bytes,shared_readonly={'context/task.json'}) as (_,workspace,_):
        service.workspace=workspace
        (workspace/'project/csrc/op_kernel/kernel.cpp').write_bytes(delivered['project/csrc/op_kernel/kernel.cpp'])
        receipt=service.query({'kind':'public_correctness'})
        assert receipt['correctness_status']=='passed',receipt
        assert measured == [True]
        service.validate_delivery(delivered)
        (workspace/'unexpected-link').symlink_to('/etc/passwd')
        rejected=service.query({'kind':'public_correctness'})
        assert rejected['available'] is False
        assert rejected['failure_log']['available'] is True
        assert 'symlink' in rejected['failure_log']['text']
        assert rejected['failure_log']['error_type']=='InvalidOperatorOutput'
        assert measured == [True]


@pytest.mark.parametrize("notes_only", [False, True])
def test_empty_or_notes_only_delivery_cannot_bypass_public_receipt(session, monkeypatch, notes_only):
    service, _, records = session
    service.__class__ = CANNPublicValidationSession
    service.require_ablation = False
    files = dict(service.original)
    if notes_only:
        files["project/DELIVERY.md"] = b"Only a checkpoint summary, no implementation."
    with pytest.raises(InvalidOperatorOutput, match="complete public correctness receipt"):
        service.validate_delivery(files)
    assert "implementation-public-validation" not in records
    # A deliberate no-change can still be validated, using the actual final bytes.
    for name, raw in files.items():
        path = service.workspace / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    monkeypatch.setattr("corsi.adapters.benchmarks.cannbench.public_validation.validate_suite",
        lambda *a, **k: dict(available=True, complete=True, operator_matches=True,
                            build_status="passed", correctness_status="passed"))
    service.query({"kind": "public_correctness"})
    service.validate_delivery(files)
    assert records["implementation-public-validation"]["coverage"] == "complete-public-suite"
