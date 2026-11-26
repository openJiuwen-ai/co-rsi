# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Behavioral contracts for the real eight-seat game and public scenario entry."""
import asyncio
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from examples.werewolf_arena.arena import evaluate, paired, play, schedule, score
from examples.werewolf_arena.game import Game, LANES, ROLES
from examples.werewolf_arena.harness import baseline, digest, transform, parse_answer
from examples.werewolf_arena.players import Player
from examples.werewolf_arena.server import Arena, checked_config


def fake_conversation(model):
    class FixtureConversation:
        def __init__(self, backend, system, directory, model_config=None):
            self.backend, self.system, self.work = backend, system, directory
            self.observation = {}
        async def ask(self, prompt, timeout):
            # This fixture models what a continuous model can reconstruct from
            # its earlier turns; the actual wire delta has its own HTTP test.
            prefix, raw = prompt.split('观察与内部工作记忆：\n', 1)
            payload = json.loads(raw)
            if isinstance(payload.get('observation'), dict):
                incoming = payload['observation']
                events = {event['seq']: event for event in self.observation.get('events', [])}
                events.update({event['seq']: event for event in incoming.get('events', [])})
                self.observation.update(incoming)
                self.observation['events'] = list(events.values())
                payload['observation'] = deepcopy(self.observation)
                prompt = prefix + '观察与内部工作记忆：\n' + json.dumps(payload)
            return await model(self.backend, self.system, prompt, self.work, timeout)
        async def close(self):
            pass
    return FixtureConversation


class GameTests(unittest.TestCase):
    def game(self):
        from examples.werewolf_arena.game import LEGACY_ROLES
        lanes = [dict(id=f'{b}-{d}', backend=b, direction=d, name=d) for b in ('jiuwenswarm','miniagent') for d in ('evidence','modeling','planning','persuasion')]
        return Game(7, roles=LEGACY_ROLES, lineup=lanes)

    def night(self, game, victim=4, check=0, potion=None):
        game.submit(0, {'target': victim})
        game.submit(1, {'target': victim})
        game.submit(2, {'target': check})
        game.submit(3, potion or {'potion': 'pass'})

    def test_secrets_do_not_cross_player_observations_or_public_state(self):
        game = self.game()
        self.assertEqual(game.observation(0)['teammates'], [1])
        self.assertNotIn('teammates', game.observation(4))
        self.assertTrue(all(p['role'] is None for p in game.view()['players']))
        self.assertIsNone(game.view()['actor'])
        game.submit(0, {'target': 4})
        self.assertFalse(any(e.get('seat') == 0 for e in game.visible_events(4)))
        game.submit(1, {'target': 4})
        game.submit(2, {'target': 1})
        game.submit(3, {'potion': 'save'})
        self.assertIn(4, game.alive)
        self.assertEqual(len([e for e in game.observation(2)['events'] if e['kind'] == 'check']), 1)
        self.assertFalse(any(e['kind'] == 'check' for e in game.observation(4)['events']))
        self.assertTrue(all(p['role'] is None for p in game.view(reveal=True)['players']))

    def test_witch_cannot_self_save_and_dying_seer_gets_no_result(self):
        game = self.game()
        self.night(game, victim=3, potion={'potion': 'save'})
        self.assertNotIn(3, game.alive)
        self.assertTrue(game.potions['save'])
        self.assertTrue(any(e['kind'] == 'fault' for e in game.events))
        game = self.game()
        self.night(game, victim=2)
        self.assertFalse(any(e['kind'] == 'check' for e in game.events))
        with self.assertRaises(ValueError):
            game.submit(2, {'speech': '死人发言'})

    def test_witch_poison_and_kill_resolve_together(self):
        game = self.game()
        self.night(game, victim=4, potion={'potion': 'poison', 'target': 0})
        self.assertEqual(game.alive, {1, 2, 3, 5, 6, 7})
        self.assertFalse(game.potions['poison'])

    def test_simultaneous_ballots_and_one_runoff(self):
        game = self.game()
        self.night(game)
        while game.phase == 'speech':
            game.submit(game.actor, {'speech': '先听大家的依据。'})
        voters = list(game.queue)
        # Seven votes: 3 each for seats 0/1, one for seat 2.
        choices = {0: 1, 1: 0, 2: 0, 3: 0, 5: 1, 6: 1, 7: 2}
        for seat in voters[:-1]:
            game.submit(seat, {'target': choices[seat]})
        self.assertFalse(any(e['kind'] == 'votes' for e in game.visible_events()))
        game.submit(voters[-1], {'target': choices[voters[-1]]})
        self.assertEqual(game.runoff, [0, 1])
        self.assertEqual(sum(e['kind'] == 'votes' for e in game.events), 1)
        for seat in list(game.queue):
            game.submit(seat, {'target': 1 if seat == 0 else 0})
        self.assertNotIn(0, game.alive)
        self.assertEqual(game.day, 2)

    def test_day_limit_and_wolf_win(self):
        game = self.game()
        game.alive = {0, 1, 2, 3}
        self.assertTrue(game.finish_if_won())
        self.assertEqual(game.winner, 'wolf')
        game = self.game()
        game.alive -= {0, 1}
        self.assertTrue(game.finish_if_won())
        self.assertEqual(game.winner, 'village')
        self.assertTrue(all(p['role'] for p in game.view(reveal=True)['players']))
        game = self.game()
        game.max_days = 1
        self.night(game)
        while game.phase == 'speech':
            game.submit(game.actor, {'speech': '依据不足。'})
        for seat in list(game.queue):
            game.submit(seat, {'target': 5 if seat != 5 else 6})
        self.assertEqual((game.winner, game.reason), ('draw', 'day_limit'))

    def test_no_bool_or_out_of_range_action(self):
        game = self.game()
        game.submit(0, {'target': True})
        self.assertTrue(any(e['kind'] == 'fault' for e in game.events))
        self.assertEqual(game.pending[0], 2)
        with self.assertRaises(ValueError):
            game.view(-1)


class ArenaTests(unittest.TestCase):
    def test_parallel_game_failure_waits_for_other_decision_cleanup(self):
        from corsi.substrate.evaluation.evaluator import ExecutionUncertain
        async def run():
            active, cleaned = [], []
            both_started = asyncio.Event()
            async def decide(player, obs, timeout):
                active.append(obs['seat'])
                if len(active) == 1:
                    await both_started.wait()
                    raise ExecutionUncertain('test owned failure')
                both_started.set()
                try:
                    await asyncio.Event().wait()
                finally:
                    cleaned.append(obs['seat'])
            with tempfile.TemporaryDirectory() as tmp, patch.object(Player, 'decide', decide):
                with self.assertRaises(ExecutionUncertain):
                    await play(schedule(3, 6)[0], work=Path(tmp), mode='native')
                self.assertEqual(len(active), 2)
                self.assertEqual(len(cleaned), 1)
                self.assertFalse((Path(tmp) / 'replay.json').exists())
        asyncio.run(run())


    def test_training_projection_preserves_every_action_without_transport_audits(self):
        from examples.werewolf_arena.optimize import training_record
        event = {'kind': 'decision', 'seat': 2, 'action': {'target': 1},
                 'evidence': {'usage': {'tokens': 999}}}
        original = dict(seed=7, roles=ROLES, lineup=LANES, winner='village',
                        reason='wolves_eliminated', events=[event], view={'events': [event]})
        projected = training_record(original)
        self.assertEqual(projected['events'], [{'kind': 'decision', 'seat': 2, 'action': {'target': 1}}])
        self.assertEqual(projected['roles'], ROLES)
        self.assertNotIn('view', projected)
        self.assertIn('evidence', original['events'][0])

    def test_invalid_optional_memory_keeps_only_a_strictly_decoded_action(self):
        repairs = []
        result = parse_answer('{"action":{"speech":"投票理由已经明确。","memory":{"reads":{"a":"b"}],"x":1}}', on_repair=repairs.append)
        self.assertEqual(result, {'action': {'speech': '投票理由已经明确。'}})
        self.assertEqual(repairs, ['discarded_invalid_memory'])
        result = parse_answer('{"action":{"potion":"poison","target":2},"memory":{"reads":broken}}')
        self.assertEqual(result['action'], {'potion': 'poison', 'target': 2})
        for invalid in ('{"action":{"target":unknown},"memory":{}}',
                        '{"action":{"speech":"未结束,"memory":{}}',
                        '{"action":{"target":1', '{"action":{"target":5},"memory":'):
            with self.assertRaises(json.JSONDecodeError):
                parse_answer(invalid)

    def test_complete_action_with_nested_memory_and_missing_outer_brace(self):
        repairs = []
        answer = parse_answer('{"action":{"speech":"明确投票理由。","memory":{"suspect":2}}', on_repair=repairs.append)
        self.assertEqual(answer, {'action': {'speech': '明确投票理由。'}, 'memory': {'suspect': 2}})
        self.assertEqual(repairs, ['closed_outer_object', 'lifted_action_memory'])
        for incomplete in ('{"action":{"speech":"未结束', '{"action":{"target":',
                           '{"action":{"target":5},"memory":'):
            with self.assertRaises(json.JSONDecodeError):
                parse_answer(incomplete)

    def test_reused_native_training_game_replays_and_does_not_reuse_scores(self):
        from examples.werewolf_arena.optimize import reuse_training_history
        from examples.werewolf_arena.players import preview_action
        from examples.werewolf_arena.harness import publish
        products = {lane['id']: baseline(lane) for lane in LANES}
        game = Game(42, roles=ROLES)
        while game.winner is None:
            seat = game.actor
            game.submit(seat, preview_action(game.observation(seat), game.lineup[seat]['direction']),
                        evidence={'backend': game.lineup[seat]['backend'], 'error': None})
        record = dict(game.record(), mode='native', products={k: digest(v) for k, v in products.items()})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            publish(root / 'replay.json', record)
            self.assertEqual(len(reuse_training_history(root / 'replay.json', root / 'history', products)), 1)
            report = json.loads((root / 'history/report.json').read_text())
            self.assertFalse(report['formal_scores_reused'])
            self.assertEqual(report['kind'], 'reused_training_history')
            publish(root / 'wrong.json', dict(record, winner='wolf' if record['winner'] != 'wolf' else 'village'))
            with self.assertRaisesRegex(ValueError, 'does not reproduce'):
                reuse_training_history(root / 'wrong.json', root / 'rejected', products)
            publish(root / 'preview.json', dict(record, mode='preview'))
            with self.assertRaisesRegex(ValueError, 'native players'):
                reuse_training_history(root / 'preview.json', root / 'rejected', products)

    def test_parallel_matches_preserve_plan_order_and_bound(self):
        in_flight = [0, 0]
        async def match(plan, products, **kwargs):
            in_flight[0] += 1
            in_flight[1] = max(in_flight)
            try:
                await asyncio.sleep(.01 * (8 - plan['index']))
                game = Game(plan['seed'], roles=plan['roles'], lineup=plan['lineup'])
                game.end('village', 'fixture')
                return dict(game.record(), plan_index=plan['index'], mode='preview')
            finally:
                in_flight[0] -= 1
        with tempfile.TemporaryDirectory() as tmp, patch('examples.werewolf_arena.arena.play', match):
            records, scores = asyncio.run(evaluate(schedule(42, 6), {p['id']: baseline(p) for p in LANES}, Path(tmp), workers=3))
            self.assertEqual([r['plan_index'] for r in records], list(range(6)))
            self.assertEqual(in_flight, [0, 3])
            self.assertTrue(all(s['complete'] for s in scores.values()))

    def test_parallel_match_failure_waits_for_siblings(self):
        in_flight = set()
        async def match(plan, products, **kwargs):
            in_flight.add(plan['index'])
            try:
                if plan['index'] == 0:
                    await asyncio.sleep(.01)
                    raise RuntimeError('fixture infrastructure failure')
                await asyncio.sleep(10)
            finally:
                in_flight.remove(plan['index'])
        with tempfile.TemporaryDirectory() as tmp, patch('examples.werewolf_arena.arena.play', match):
            with self.assertRaisesRegex(RuntimeError, 'fixture infrastructure failure'):
                asyncio.run(evaluate(schedule(42, 6), {p['id']: baseline(p) for p in LANES}, Path(tmp), workers=3))
            self.assertEqual(in_flight, set())

    def test_real_smart_quote_response_repairs_delimiters_without_rewriting_prose(self):
        repairs = []
        actual = parse_answer('{"action":{"target":5},"memory":{"vote_plan":"保护队友，给对手制造压力”,"notes":"仍保留“怀疑”这个表述"}}', on_repair=repairs.append)
        self.assertEqual(actual['action'], {'target': 5})
        self.assertEqual(actual['memory']['vote_plan'], '保护队友，给对手制造压力')
        self.assertEqual(actual['memory']['notes'], '仍保留“怀疑”这个表述')
        self.assertEqual(repairs, ['smart_quote_delimiters'])
        repairs.clear()
        original = {'action': {'speech': '“我认为”，请核对投票。'}, 'memory': {}}
        self.assertEqual(parse_answer(json.dumps(original, ensure_ascii=False), on_repair=repairs.append), original)
        self.assertEqual(repairs, [])
        with self.assertRaises(json.JSONDecodeError):
            parse_answer('{"action":{"target":5},"memory":')

    def test_reasoning_models_receive_sufficient_configurable_output_budget(self):
        from examples.werewolf_arena.players import model_config, output_limit
        with patch.dict('os.environ', {'OPENAI_API_KEY': 'fixture', 'OPENAI_BASE_URL': 'http://fixture',
                                      'MODEL_NAME': 'reasoning-fixture'}, clear=True):
            self.assertIsNone(model_config()['max_tokens'])
            self.assertIsNone(output_limit('OPTIMIZER'))
            with patch.dict('os.environ', {'CORSI_WEREWOLF_PLAYER_MAX_TOKENS': '8192'}):
                self.assertEqual(model_config()['max_tokens'], 8192)
            for bad in ('0', '-1', 'invalid'):
                with patch.dict('os.environ', {'CORSI_WEREWOLF_PLAYER_MAX_TOKENS': bad}):
                    with self.assertRaises(ValueError):
                        model_config()


    def test_native_player_consumes_candidate_and_isolates_memory(self):
        async def run():
            received = []
            async def model(backend, system, prompt, work, timeout):
                payload = json.loads(prompt.split('观察与内部工作记忆：\n', 1)[1])
                received.append((backend, system, payload))
                return json.dumps({'action': {'speech': '模型原始发言'}, 'memory': {'own': payload['observation']['seat']}}), {
                    'backend': backend, 'status': 'finished', 'error': None, 'usage': {'unknown': True}}
            candidate = dict(baseline(LANES[0]), source='''
export function prepare({observation,memory}) { return {observation,memory,guidance:"测试候选证据整理"}; }
export function finish({answer}) { return {action:{speech:"候选后处理发言"},memory:answer.memory}; }
''')
            with tempfile.TemporaryDirectory() as tmp, patch('examples.werewolf_arena.task.context.game.conversation.Conversation', fake_conversation(model)):
                game = Game(7, roles=ROLES)
                game.phase, game.queue = 'speech', [4]
                a = Player(LANES[0], candidate, mode='native', work=Path(tmp) / 'a')
                b = Player(LANES[4], mode='native', work=Path(tmp) / 'b')
                action, _, fault = await a.decide(game.observation(4), 10)
                self.assertIsNone(fault)
                self.assertEqual(action['speech'], '候选后处理发言')
                self.assertEqual(received[0][2]['guidance'], '测试候选证据整理')
                self.assertEqual(a.memory, {'own': 4})
                self.assertEqual(b.memory, {})
                self.assertNotIn('teammates', received[0][2]['observation'])
        asyncio.run(run())

    def test_native_game_tools_free_protocol_through_actual_harness(self):
        async def run():
            requests = []
            async def model(backend, system, prompt, work, timeout):
                from examples.werewolf_arena.players import preview_action
                payload = json.loads(prompt.split('观察与内部工作记忆：\n', 1)[1])
                obs = payload['observation']
                requests.append((backend, obs))
                return json.dumps({'action': preview_action(obs, 'evidence'), 'memory': {}}), {
                    'backend': backend, 'status': 'finished', 'error': None, 'usage': {'unknown': True}}
            with tempfile.TemporaryDirectory() as tmp, patch('examples.werewolf_arena.task.context.game.conversation.Conversation', fake_conversation(model)):
                record = await play(schedule(42, 6)[0], mode='native', work=Path(tmp), max_days=1)
                self.assertIn(record['winner'], {'draw', 'wolf', 'village'})
                self.assertEqual({r[0] for r in requests}, {'jiuwenswarm', 'miniagent', 'codex'})
                self.assertFalse(any(e['kind'] == 'fault' for e in record['events']))
                for _, observation in requests:
                    self.assertNotIn('roles', observation)
                    if observation['role'] != 'wolf':
                        self.assertNotIn('teammates', observation)
        asyncio.run(run())


    def test_schedule_role_and_seat_balance(self):
        plans = schedule(42, 24)
        for lane in LANES:
            seats, roles = [], []
            for p in plans:
                seat = next(i for i, l in enumerate(p['lineup']) if l['id'] == lane['id'])
                seats.append(seat)
                roles.append(p['roles'][seat])
            self.assertEqual(Counter(seats), Counter({s: 4 for s in range(6)}))
            self.assertEqual(Counter(roles), Counter(wolf=8, guard=4, seer=4, villager=8))
        self.assertEqual(plans, schedule(42, 24))
        with self.assertRaises(ValueError):
            schedule(42, 7)

    def test_full_preview_batch_and_paired_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            products = {p['id']: baseline(p) for p in LANES}
            records, scores = asyncio.run(evaluate(schedule(42, 6), products, Path(tmp), mode='preview'))
            self.assertEqual(len(records), 6)
            for lane in LANES:
                s = scores[lane['id']]
                self.assertEqual(s['counts'], {'wolf': 2, 'village': 4})
                self.assertTrue(s['complete'])
                self.assertFalse(paired(s, s)['promoted'])
                self.assertEqual(s['faults'], 0)
            self.assertEqual(records[0]['mode'], 'preview')
            self.assertTrue((Path(tmp) / 'game-0000/replay.json').is_file())

    def test_draw_and_timeout_are_in_denominator(self):
        record = {'roles': ROLES, 'lineup': LANES, 'winner': 'draw', 'events': []}
        s = score([record], LANES[0]['id'], expected=2)
        self.assertFalse(s['complete'])
        self.assertEqual(s['counts']['wolf'], 1)
        self.assertEqual(s['total_wins'], 0)

    def test_paired_promotion_uses_balanced_roles_not_raw_wins(self):
        parent = {'complete': True, 'counts': {'wolf': 2, 'village': 6},
                  'balanced_win_rate': .5, 'teams': ['wolf']*2 + ['village']*6,
                  'outcomes': [1, 0, 1, 1, 1, 0, 0, 0]}
        # One extra wolf win outweighs losing one village win under equal team weights.
        candidate = dict(parent, balanced_win_rate=2/3, outcomes=[1, 1, 1, 1, 0, 0, 0, 0])
        result = paired(parent, candidate)
        self.assertTrue(result['promoted'])
        self.assertAlmostEqual(result['delta'], 1/6)
        self.assertEqual((result['paired_wins'], result['paired_losses']), (1, 1))
        self.assertFalse(paired(parent, dict(candidate, complete=False))['promoted'])

    def test_uncertain_native_cleanup_stops_instead_of_falling_back(self):
        async def run():
            from corsi.substrate.evaluation.evaluator import ExecutionUncertain
            async def uncertain(*args):
                raise ExecutionUncertain('Owned process cleanup unconfirmed')
            with tempfile.TemporaryDirectory() as tmp, patch('examples.werewolf_arena.task.context.game.conversation.Conversation', fake_conversation(uncertain)):
                player = Player(LANES[0], mode='native', work=Path(tmp))
                game = Game(7, roles=ROLES)
                with self.assertRaises(ExecutionUncertain):
                    await player.decide(game.observation(0), 10)
        asyncio.run(run())

    def test_real_config_validation(self):
        for body in ({'games': True}, {'rounds': 0}, {'evaluation_games': 9}, {'api_key': 'x'}):
            with self.assertRaises(ValueError):
                checked_config(body)
        self.assertEqual(checked_config({})['evaluation_games'], 6)

    def test_candidate_transform_and_deadline(self):
        async def run():
            p = baseline(LANES[0])
            self.assertEqual((await transform(p, 'finish', {'answer': {'target': 1}, 'memory': {}}))['action'], {'target': 1})
            for source in ('export function prepare(){while(true){}}',
                           'export function prepare(){return {secret:process.env}}',
                           'import fs from "node:fs"; export function prepare(){return {}}'):
                with self.assertRaises(ValueError):
                    await transform(dict(p, source=source), 'prepare', {})
        asyncio.run(run())


if __name__ == '__main__':
    unittest.main()


