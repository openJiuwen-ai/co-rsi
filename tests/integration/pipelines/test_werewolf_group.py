# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Managed group Recipe with real task matches and offline edit Workers."""
import asyncio
import json
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace

import pytest

from examples.werewolf_arena.managed import recipe, TASK, project
from examples.werewolf_arena.game import LANES
from corsi.kernel.recipe import normalize_recipe
from corsi.kernel.assembly import create_run, resume_run


def test_harness_task_declares_two_workers_per_framework_and_only_own_product():
    value = recipe(TASK)
    agents = value['orchestrator']['operators']['optimize']['config']['role_agents']
    assert len(agents) == 6
    for backend in ('jiuwenswarm', 'miniagent', 'codex'):
        assert sum(agent['args'][agent['args'].index('--backend')+1] == backend for agent in agents.values()) == 2
    entries = json.loads((TASK/'context/task.json').read_text())['agents']
    for entry in entries:
        assert entry['editable'] == [f"agents/{entry['id']}/harness.json"]
        assert (TASK/entry['objective_file']).is_file()
    assert value['orchestrator']['use'] == 'artifact_group'
    assert value['orchestrator']['operators']['gate']['use'] == 'group_lexicographic'


@pytest.mark.usefixtures('local_component_checks')
def test_real_task_recipe_freezes_opponents_rejects_equal_harness_and_resumes(tmp_path):
    source = tmp_path/'task'
    shutil.copytree(TASK, source, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    agents = {}
    trace = tmp_path/'edits.jsonl'
    for index, lane in enumerate(LANES):
        name = lane['id']
        script = ("import json,sys; from pathlib import Path; "
            "root=Path(sys.argv[1]); name=sys.argv[3]; p=root/('agents/'+name+'/harness.json'); "
            "v=json.loads(p.read_text()); "
            + ("v['system']+=' candidate'; p.write_text(json.dumps(v)); " if index in (0,4) else '')
            + "f=open(sys.argv[4],'a'); f.write(json.dumps({'agent':name})+'\\n'); f.close()")
        agents[name] = dict(backend='command', command=sys.executable,
            args=['-c', script, '{workspace}', '{prompt_file}', name, str(trace)], env=['PYTHONPATH'])
    config = recipe(source, rounds=1, games=6, optimize_seconds=30, decision_seconds=5,
                    game_seconds=30, mode='preview', role_agents=agents, rollout_workers=4)
    config['target']['adapter']['module'] = 'tests.support.werewolf_batch'
    directory = tmp_path/'run'
    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=directory) as run:
        def interrupted(label):
            if label == 'group:candidate-evaluations-recorded':
                raise InterruptedError('after independent candidate reports, before Gates')
        run._kernel.checkpoint = interrupted
        with pytest.raises(InterruptedError, match='before Gates'):
            run.run()
    before = {path.relative_to(directory).as_posix(): path.read_bytes() for path in (directory/'task-evidence').rglob('summary.json')}
    assert len(before) == 18
    with resume_run(directory) as run:
        result = run.run()
    decisions = result['group_rounds'][0]['decisions']
    assert {name: row['status'] for name, row in decisions.items()} == {
        lane['id']: 'rejected_gate' if i in (0,4) else 'no_change' for i,lane in enumerate(LANES)}
    assert len(trace.read_text().splitlines()) == 6
    projected = project(directory)
    assert len(projected['rounds']) == 1
    assert all(not d['promoted'] for d in projected['rounds'][0]['decisions'].values())
    assert all(0 <= d['baseline']['balanced_win_rate'] <= 1 for d in projected['rounds'][0]['decisions'].values())
    records = list((directory/'task-evidence').rglob('replay.json'))
    assert len(records) == 18  # Six frozen parents and two one-role candidates.
    assert all(json.loads(path.read_text())['mode'] == 'preview' for path in records)
    snapshots = json.loads((directory/'batch-snapshots.json').read_text())
    calls = [dict(snapshot=value['snapshot'], ordinal=snapshots.index(value['snapshot']),
                  start=value['started_at'], end=value['finished_at'])
             for value in (json.loads(raw) for raw in before.values())]
    first = [call for call in calls if call['ordinal'] == 1]
    second = [call for call in calls if call['ordinal'] == 2]
    assert len(first) == len(second) == 6
    assert min(call['start'] for call in second) < max(call['end'] for call in first)
    points = sorted([(call['start'], 1) for call in calls] + [(call['end'], -1) for call in calls])
    active = peak = 0
    for _, delta in points:
        active += delta
        peak = max(peak, active)
    assert peak == 4
    with resume_run(directory) as run:
        assert run.run() == result
    assert len(trace.read_text().splitlines()) == 6
    assert {path.relative_to(directory).as_posix(): path.read_bytes() for path in (directory/'task-evidence').rglob('summary.json')} == before


@pytest.mark.parametrize('backend', ['miniagent', 'jiuwenswarm', 'codex'])
def test_native_worker_keeps_complete_intermediate_file_after_model_failure(tmp_path, monkeypatch, backend):
    from corsi.adapters.workers import native_edit
    workspace, state = tmp_path/'workspace', tmp_path/'state'
    workspace.mkdir(); state.mkdir()
    product = workspace/'harness.json'
    product.write_text('{"version":0}')
    prompt = tmp_path/'TASK.md'
    prompt.write_text('Edit only harness.json; produce complete intermediate versions.')
    async def failed_call(actual, prompt, root, resources, editable, seconds):
        assert actual == backend
        product.write_text('{"version":1}')
        return '', dict(status='error', error='output limit reached', usage={})
    monkeypatch.setattr(native_edit, 'call_backend', failed_call)
    asyncio.run(native_edit.edit(SimpleNamespace(workspace=workspace,state_dir=state,prompt_file=prompt,
        tools_file=None,seconds=30,backend=backend,editable=['harness.json'],agent_id='a')))
    assert json.loads(product.read_text())['version'] == 1
    audit = json.loads((state/'native-worker.json').read_text())
    assert audit['stopped'] is True and audit['turns'][0]['status'] == 'error'


@pytest.mark.parametrize('settings,expected', [({},32000),({'max_tokens':None},None),({'max_tokens':512},512)])
def test_task_file_controls_output_limit_without_changing_worker_default(tmp_path, monkeypatch, settings, expected):
    from corsi.adapters.workers import native_edit
    workspace, state = tmp_path/'workspace', tmp_path/'state'
    workspace.mkdir(); state.mkdir()
    (workspace/'worker.json').write_text(json.dumps(settings))
    prompt=tmp_path/'TASK.md'; prompt.write_text('Edit only harness.json.')
    async def call(backend, prompt, work, resources, editable, seconds, *, max_tokens=32000):
        assert max_tokens == expected
        return '{"done":true}', dict(status='finished',error=None)
    monkeypatch.setattr(native_edit,'call_backend',call)
    asyncio.run(native_edit.edit(SimpleNamespace(workspace=workspace,state_dir=state,prompt_file=prompt,
        tools_file='worker.json',seconds=30,backend='miniagent',editable=['harness.json'],agent_id='a')))
    assert json.loads((state/'native-worker.json').read_text())['stopped']
