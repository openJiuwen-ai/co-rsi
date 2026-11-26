# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Published Jiuwen studies preserve their paired MiniAgent method conditions."""
import pytest
import yaml

from corsi.run.experiment import load_experiment, plan_experiment
from tests.support.jiuwenswarm_methods_fixtures import _native
from tests.support.paths import PROJECT

STUDY = PROJECT / 'experiments/harness-method-comparison'
METHODS = ('component', 'gepa', 'ace', 'opro', 'ahe')


@pytest.mark.parametrize('path', [
    *sorted(STUDY.glob('jiuwenswarm-*.yaml')),
    *sorted((PROJECT / 'experiments/transfer').glob('jiuwenswarm-*.yaml')),
])
def test_published_linux_container_paths_remain_absolute_after_migration(path):
    authored = yaml.safe_load(path.read_text(encoding='utf-8'))
    assert authored['schema_version'] == 3
    if 'environment' in authored['agent']:
        assert authored['agent']['environment'] == '/opt/corsi-backends/jiuwenswarm'
    if 'transfer_from' in authored:
        assert authored['transfer_from'].startswith('/work/')


def configuration(benchmark, method):
    return load_experiment(STUDY / f'jiuwenswarm-{benchmark}-{method}.yaml')['config']


@pytest.mark.parametrize('benchmark', ('searchqa',))
@pytest.mark.parametrize('method', METHODS)
def test_published_conditions_preserve_algorithm_and_paired_baseline(benchmark, method):
    actual = configuration(benchmark, method)
    reference = (PROJECT / 'examples/searchqa_harness/searchqa.yaml'
                 if (benchmark, method) == ('searchqa', 'component')
                 else STUDY / f'miniagent-{benchmark}-{method}.yaml')
    mini = load_experiment(reference)['config']
    baseline = configuration(benchmark, 'baseline')
    for key in ('benchmark', 'evaluation', 'system_prompt'):
        assert actual[key] == baseline[key] == mini[key]
    for key in ('loop', 'training'):
        assert actual[key] == mini[key]
    for key in ('strategy', 'search', 'edit_budget', 'max_evidence_chars', 'objective'):
        assert actual['evolution'].get(key) == mini['evolution'].get(key)
    for key in ('backend', 'resources', 'environment', 'target', 'components'):
        assert actual['agent'][key] == baseline['agent'][key]
    target = actual['agent']['target']
    for key in ('max_tokens', 'max_retry_tokens', 'max_turns', 'timeout', 'failure_policy',
                'model_env', 'api_key_env', 'base_url_env', 'reasoning_effort',
                'model_only_network', 'trusted_model_gateway', 'upstream_stream'):
        assert target[key] == mini['agent']['target'][key]
    assert target['container_image'] == 'corsi-jiuwenswarm:latest'
    assert target['max_tokens'] == 16384 and target['timeout'] == 300 and target['max_calls'] == 11
    assert actual['agent']['worker']['model_env'] == 'WORKER_MODEL_NAME'
    assert actual['evolution']['editable_components'] == (
        ['prompt', 'skill', 'config'] if method in ('component', 'ahe') else ['prompt'])
    assert actual['evolution']['readonly_components'] == []


@pytest.mark.parametrize('benchmark', ('searchqa',))
@pytest.mark.parametrize('method,orchestrator', [
    ('component', 'default'), ('gepa', 'population'), ('ace', 'ace'),
    ('opro', 'batch'), ('ahe', 'ahe'),
])
def test_published_conditions_compile_with_native_worker_roles(benchmark, method, orchestrator, tmp_path, monkeypatch):
    _native(tmp_path, monkeypatch)
    destination = tmp_path / 'not-created'
    result = plan_experiment(STUDY / f'jiuwenswarm-{benchmark}-{method}.yaml', destination)
    assert not destination.exists()
    recipe = result['recipe']
    assert recipe['orchestrator']['use'] == orchestrator
    assert recipe['target']['adapter']['config']['backend'] == 'jiuwenswarm'
    worker = recipe['worker']['client']
    assert worker['config']['backend'] == ('miniagent' if method == 'ahe' else 'jiuwenswarm')
    if method == 'opro':
        assert recipe['orchestrator']['config']['candidate_count'] == 4
        assert recipe['orchestrator']['operators']['score'] == dict(use='full_train_batch_scorer')
    if method == 'component':
        assert recipe['loop']['max_attempts'] == 4
        assert result['resolved']['config']['training']['batch_size'] == 8


def test_prompt_only_control_preserves_task_and_readonly_resources(tmp_path, monkeypatch):
    full = configuration('searchqa', 'component')
    prompt = configuration('searchqa', 'component-prompt')
    for key in ('agent', 'benchmark', 'evaluation', 'training', 'loop', 'system_prompt'):
        assert full[key] == prompt[key]
    _native(tmp_path, monkeypatch)
    recipe = plan_experiment(STUDY / 'jiuwenswarm-searchqa-component-prompt.yaml', tmp_path / 'unused')['recipe']
    assert recipe['scope']['editable'] == ['prompts/system.md']
    assert set(recipe['scope']['readonly']) == {'skills/**', 'agent.yaml'}
