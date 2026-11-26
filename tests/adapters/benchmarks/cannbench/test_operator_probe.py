# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Final-source receipts, A/B ordering and non-forgeable delivery checks."""
import json
from types import SimpleNamespace
from pathlib import Path

import pytest

from corsi.adapters.benchmarks.cannbench.product import CannBenchProductBenchmark
from corsi.adapters.benchmarks.cannbench.operator_probe import CANNProbeSession, validate_operator_request
from corsi.contracts.validation import InvalidOperatorOutput
from tests.support.cannbench_product import inputs


@pytest.fixture
def session(tmp_path):
    dataset, source, _ = inputs(tmp_path)
    (dataset / 'tasks/level1/exp/cases.yaml').write_text('cases: [{case_id: 1}]')
    files = {'project/' + p.relative_to(source).as_posix(): p.read_bytes()
             for p in source.rglob('*') if p.is_file()}
    files['project/csrc/op_kernel/kernel.cpp'] = b'old source'
    files['context/task.json'] = b'{"objective":"preserve semantics"}'
    root = tmp_path / 'session'
    workspace, state = root / 'workspace', root / 'state'
    state.mkdir(parents=True)
    for name, data in files.items():
        path = workspace / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    candidate = SimpleNamespace(list_paths=lambda: tuple(files), read_bytes=files.__getitem__,
        access=lambda p: 'readonly' if p.startswith('context/') else 'editable')
    config = CannBenchProductBenchmark.normalize_config(dict(dataset_root=str(dataset), operators=['level1/exp'],
        train=1, val=1, test=0, mode='official', eval=dict(command='bash scripts/run_evaluation.sh', timeout=30)), base_dir=None)
    records = {}
    ctx = SimpleNamespace(call_id='optimize', config={'benchmark': json.dumps(dict(
        module='corsi.adapters.benchmarks.cannbench.product', name='CannBenchProductBenchmark', config=config))},
        record=records.__setitem__)
    service = CANNProbeSession(workspace, state, candidate, ctx, {'require_delivery_validation': True},
        timeout=60, uid=None, max_bytes=1024*1024)
    path = workspace / 'project/csrc/op_kernel/kernel.cpp'
    path.write_bytes(b'improved source')
    delivered = dict(files, **{'project/csrc/op_kernel/kernel.cpp': b'improved source'})
    return service, delivered, records


def ablate(service, monkeypatch):
    monkeypatch.setattr(service, '_experiment', lambda *args: dict(available=True, verdict='PASS', build_status='passed'))
    assert service.query(dict(kind='experiment', experiment='mechanism', descriptions={'A':'control','B':'variant'}))['verdict'] == 'PASS'


def test_source_claims_without_real_receipts_cannot_be_delivered(session):
    service, delivered, _ = session
    delivered['project/DELIVERY.md'] = b'ALL CHECKS PASSED'
    with pytest.raises(InvalidOperatorOutput, match='A/B ablation'):
        service.validate_delivery(delivered)


@pytest.mark.parametrize('stage', ['runtime', 'correctness'])
def test_ablation_failed_arms_preserve_failure_logs(session, monkeypatch, stage):
    from corsi.adapters.benchmarks.cannbench.ablation import measure_pair
    from corsi.substrate.evaluation.evaluator import AdapterError
    service, _, _ = session
    case = dict(case_id='level1/exp_1', status='failed',
                failure_log=dict(stage=stage, text='RuntimeError: public failure', available=True, filtered=True))
    feedback = dict(cases=[case], evaluation=dict(build_status='passed', exit_code=1),
                    failure_log=dict(stage=stage, text='RuntimeError: public failure', available=True, filtered=True))
    def fail(*args, **kwargs):
        raise AdapterError('Official evaluation failed', facts=dict(public_feedback=feedback))
    monkeypatch.setattr(CannBenchProductBenchmark, '_official', fail)
    result = measure_pair(service.benchmark, {'A': {'kernel.cpp': b'control'},
        'B': {'kernel.cpp': b'variant'}}, {'level1/exp_1'}, timeout=30)
    assert result['verdict'] == 'NO_VERDICT'
    for arm in result['arms'].values():
        assert arm['failure_log']['stage'] == stage
        assert arm['cases'][0]['failure_log']['available']
        assert arm['exit_code'] == 1


def test_ablation_alone_does_not_validate_final_source(session, monkeypatch):
    service, delivered, _ = session
    ablate(service, monkeypatch)
    with pytest.raises(InvalidOperatorOutput, match='final source'):
        service.validate_delivery(delivered)


@pytest.mark.parametrize('build,correct', [('passed','passed'), ('failed','passed'), ('passed','failed')])
def test_final_receipt_requires_build_and_correctness_and_matches_bytes(session, monkeypatch, build, correct):
    service, delivered, records = session
    ablate(service, monkeypatch)
    monkeypatch.setattr(service.benchmark, 'measure_probe', lambda *a, **k: dict(
        available=correct=='passed',build_status=build,correctness_status=correct))
    value = service.query({'case_id':'1'})
    if build != 'passed' or correct != 'passed':
        assert 'delivery_source_sha256' not in value
        with pytest.raises(InvalidOperatorOutput): service.validate_delivery(delivered)
        return
    assert value['delivery_source_sha256']
    service.validate_delivery(delivered)
    assert records['implementation-public-validation']['passed'] is True
    service.validate_delivery(dict(delivered, **{'project/DELIVERY.md':b'Updated notes'}))
    with pytest.raises(InvalidOperatorOutput, match='final source'):
        service.validate_delivery(dict(delivered, **{'project/csrc/op_kernel/kernel.cpp':b'later unverified edit'}))


def test_case_probe_before_ablation_must_be_repeated_after_ablation(session, monkeypatch):
    service, delivered, _ = session
    monkeypatch.setattr(service.benchmark, 'measure_probe', lambda *a, **k: dict(
        available=True,build_status='passed',correctness_status='passed'))
    first = service.query({'case_id':'1'})
    assert first['measurement_reuse']['hit'] is False
    assert 'delivery_source_sha256' not in first
    ablate(service, monkeypatch)
    with pytest.raises(InvalidOperatorOutput): service.validate_delivery(delivered)
    reused = service.query({'case_id':'1'})
    assert reused['measurement_reuse']['hit'] is True
    assert reused['delivery_source_sha256']
    service.validate_delivery(delivered)


def test_probe_rejects_command_and_path_overrides():
    for request in ({'case_id':'1','command':'ssh'}, {'kind':'experiment','experiment':'../escape','descriptions':{'A':'a','B':'b'}}):
        with pytest.raises(ValueError): validate_operator_request(request, {'1':'level1/exp_1'})


def test_worker_trusts_public_probe_sidecars_without_private_receipts(session):
    from corsi.adapters.workers.agentic.cli import normalize_agent, launch
    service, _, _ = session
    state = service.workspace.parent / 'state'
    prompt = state / 'TASK.md'
    prompt.write_text('Use the public probe service')
    argv = launch(normalize_agent({}),service.workspace,state,prompt,'session',
                  trusted_dirs=service.trusted_directories())['argv']
    trusted = [argv[i+1] for i,value in enumerate(argv) if value=='--trusted-dir']
    assert trusted == [str(service.workspace),str(service.root),str(service.experiments)]
    assert str(service.benchmark.directory) not in trusted
