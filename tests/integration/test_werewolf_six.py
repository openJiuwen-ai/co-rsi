# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import asyncio
from collections import Counter

from examples.werewolf_arena.game import Game, ROLES, LANES
from examples.werewolf_arena.arena import play, schedule


def test_six_seats_three_backends_and_complete_role_rotation():
    assert len(ROLES) == len(LANES) == 6
    assert Counter(lane['backend'] for lane in LANES) == dict(jiuwenswarm=2, miniagent=2, codex=2)
    plans = schedule(42, 6)
    for lane in LANES:
        assignments = [p['roles'][[row['id'] for row in p['lineup']].index(lane['id'])] for p in plans]
        assert Counter(assignments) == Counter(ROLES)


def test_guard_blocks_wolf_attack_and_cannot_repeat_or_leak():
    game = Game(1, roles=ROLES)
    game.submit(0, dict(target=4))
    game.submit(1, dict(target=4))
    game.submit(2, dict(target=0))
    assert game.phase == 'night_guard'
    assert 3 in game.observation(3)['legal_targets']  # Self-protection is legal.
    game.submit(3, dict(target=4))
    assert 4 in game.alive
    assert game.phase == 'speech'
    assert all(e.get('action') != dict(target=4) for e in game.observation(5)['events'])
    game.phase, game.queue = 'night_guard', [3]
    assert 4 not in game.observation(3)['legal_targets']


def test_preview_six_game_ends_with_valid_privacy_and_roles(tmp_path):
    record = asyncio.run(play(schedule(3, 6)[0], work=tmp_path, mode='preview', max_days=3))
    assert len(record['roles']) == 6
    assert record['winner'] in ('wolf', 'village', 'draw')
    assert not any(role == 'witch' for role in record['roles'])


def test_local_probe_exposes_records_without_native_session_storage(monkeypatch, capsys):
    import json
    from pathlib import Path
    import runpy
    import sys
    from types import SimpleNamespace
    from examples.werewolf_arena.managed import TASK
    created = []
    async def fake_match(request):
        output = Path(request['output'])
        created.append(output)
        (output / 'private-session.json').write_text('{"session_id":"PRIVATE-NATIVE-ID"}')
        replay = dict(seed=1, roles=list(ROLES), lineup=LANES, winner='wolf', reason='fixture',
            events=[dict(kind='decision', action=dict(target=4), evidence=dict(session_id='PRIVATE-NATIVE-ID'))])
        path = output / 'replay.json'
        path.write_text(json.dumps(replay))
        return dict(replay=str(path), winner='wolf')
    monkeypatch.setitem(sys.modules, 'match', SimpleNamespace(match=fake_match))
    monkeypatch.setenv('CORSI_ACTIVE_AGENT', LANES[0]['id'])
    monkeypatch.chdir(TASK)
    runpy.run_path(str(TASK / 'context/tools/probe.py'), run_name='__main__')
    output = capsys.readouterr().out
    result = json.loads(output)
    assert result['training_record']['events'][0]['action'] == dict(target=4)
    assert 'PRIVATE-NATIVE-ID' not in output and 'replay' not in result
    assert all(not path.exists() for path in created)


def test_six_rotations_have_equal_faction_weight(monkeypatch, tmp_path):
    from examples.werewolf_arena.managed import TASK
    from examples.werewolf_arena.task.context.tools import match as entry
    monkeypatch.chdir(TASK)
    winner = ['wolf']
    async def fake_play(plan, *args, **kwargs):
        return dict(winner=winner[0], reason='fixture', mode='preview', events=[])
    monkeypatch.setattr(entry, 'play', fake_play)
    async def scenario():
        ids = [lane['id'] for lane in LANES]
        for faction in ('wolf', 'village'):
            winner[0] = faction
            scores = []
            for shift in range(6):
                result = await entry.match(dict(group=dict(order=ids[shift:]+ids[:shift], seed=42),
                    cohort=0, output=str(tmp_path), mode='preview', decision_seconds=1, game_seconds=1))
                scores.append(result['metrics'])
            for lane in ids:
                assert sum(row[lane+'.balanced_win_rate'] for row in scores)/6 == .5
    asyncio.run(scenario())
