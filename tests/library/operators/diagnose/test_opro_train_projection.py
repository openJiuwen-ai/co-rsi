# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""OPRO's C binding bounds Train trajectories without changing history identity."""
from copy import deepcopy
import json
from types import SimpleNamespace

import pytest

from corsi.contracts.models import ScopeView
from library.operators.diagnose.opro_history_diagnoser import OPROHistoryDiagnoser
from tests.support.resource_policy import Model, context


def test_opro_actual_worker_receives_bounded_train_evidence_and_same_history_query():
    requests = []
    history = SimpleNamespace(query=lambda query: requests.append(query) or dict(content='[]', total_chars=2, next_offset=None))
    rollout = dict(split='train', snapshot_id='parent', evaluation_id='public-evaluation', items=[dict(
        task_id='train-1', status='graded', scores=dict(correct=0), calls=[dict(stage='execute', result=dict(output=dict(
            task_prompt='Public question', answer='Wrong answer', error=None, trace='X'*200000,
            private_judge='DO_NOT_SEND_JUDGE_ENVELOPE')))])])
    before = deepcopy(rollout)
    model, records = Model(['{"summary":"Insufficient evidence","findings":[]}']), {}
    ctx = context(model, records)
    ctx.history = history
    ctx.experiences = ()
    result = OPROHistoryDiagnoser(components={'instruction': ['main.py']},
        optimization_object=dict(kind='instruction', paths=['main.py']), max_evidence_chars=128).diagnose(
            ScopeView('parent', {'main.py': b'General instructions'}), rollout, ctx)
    sent = model.requests[0]['messages']
    data = json.loads(sent[1]['content'])
    assert len(sent[1]['content']) < 4000
    assert data['rollout']['evaluation_id'] == 'public-evaluation'
    item = data['rollout']['items'][0]
    assert (item['task_id'], item['status'], item['scores']) == ('train-1', 'graded', dict(correct=0))
    assert item['outputs'][0]['task_prompt'] == 'Public question'
    assert item['outputs'][0]['answer'] == 'Wrong answer'
    assert '[Train evidence truncated]' in item['outputs'][0]['trace']
    assert 'DO_NOT_SEND_JUDGE_ENVELOPE' not in json.dumps(model.requests)
    assert requests[0]['compare_to'] == 'public-evaluation'
    assert requests[0]['paths'] == ['main.py']
    assert rollout == before and len(model.requests) == 1
    assert json.loads(result.summary)['analysis'] == 'Insufficient evidence'


@pytest.mark.parametrize('fence', ['```json\n', '```\n'])
def test_opro_reuses_complete_json_envelope_without_extra_model_calls(fence):
    body = '{"summary":"Train evidence is insufficient","findings":[]}'
    raw = fence + body + '\n```'
    model, records = Model([raw]), {}
    ctx = context(model, records)
    ctx.history = SimpleNamespace(query=lambda _: dict(content='[]', total_chars=2, next_offset=None))
    ctx.experiences = ()
    result = OPROHistoryDiagnoser(components={'instruction': ['main.py']},
        optimization_object=dict(kind='instruction', paths=['main.py'])).diagnose(
            ScopeView('parent', {'main.py': b'Instructions'}),
            dict(split='train', snapshot_id='parent', evaluation_id='train-eval', items=[]), ctx)
    assert json.loads(result.summary)['analysis'] == 'Train evidence is insufficient'
    assert len(model.requests) == 1
    assert records['diagnosis-envelope'] == dict(kind='complete_json_fence')
    assert any(value.get('output') == raw for key, value in records.items() if key.endswith('-response'))


@pytest.mark.parametrize('body', [
    '{"summary":"Bad","summary":"Duplicate","findings":[]}',
    '{"summary":"Bad","findings":[],"unexpected":true}',
    '{"summary":"Bad","findings":[{"observation":"O","hypothesis":"H","task_ids":["sealed"],"paths":[],"components":[],"insufficient_evidence":""}]}',
])
def test_opro_envelope_never_repairs_duplicate_keys_schema_or_private_references(body):
    model = Model(['```json\n' + body + '\n```'])
    ctx = context(model, {})
    ctx.history = SimpleNamespace(query=lambda _: dict(content='[]', total_chars=2, next_offset=None))
    ctx.experiences = ()
    with pytest.raises(ValueError):
        OPROHistoryDiagnoser(components={'instruction': ['main.py']},
            optimization_object=dict(kind='instruction', paths=['main.py'])).diagnose(
                ScopeView('parent', {'main.py': b'Instructions'}),
                dict(split='train', snapshot_id='parent', evaluation_id='train-eval', items=[]), ctx)
    assert len(model.requests) == 1
