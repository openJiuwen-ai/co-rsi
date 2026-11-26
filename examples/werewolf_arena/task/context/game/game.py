# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Authoritative rules. Observations are projections, never shared game objects."""
from collections import Counter
from copy import deepcopy
import random
import json
from pathlib import Path

LEGACY_ROLES = ('wolf', 'wolf', 'seer', 'witch', 'villager', 'villager', 'villager', 'villager')
ROLE_NAMES = {'wolf': '狼人', 'seer': '预言家', 'witch': '女巫', 'guard': '守卫', 'villager': '村民'}
_CONFIG = json.loads((Path(__file__).parents[1] / 'runtime.json').read_text(encoding='utf-8'))
DIRECTIONS, LANES = _CONFIG['directions'], _CONFIG['lanes']
ROLES = tuple(_CONFIG.get('roles', LEGACY_ROLES))


class Game:
    def __init__(self, seed, *, roles=None, lineup=None, max_days=10, game_id='local'):
        self.rng = random.Random(seed)
        self.seed, self.game_id, self.max_days = seed, game_id, max_days
        self.roles = list(roles or ROLES)
        if Counter(self.roles) not in (Counter(ROLES), Counter(LEGACY_ROLES)):
            raise ValueError('Roles must match the task role configuration')
        if roles is None:
            self.rng.shuffle(self.roles)
        self.lineup = deepcopy(lineup or LANES)
        if len(self.lineup) != len(self.roles) or len({p['id'] for p in self.lineup}) != len(self.roles):
            raise ValueError('Distinct seats must match the task roles')
        self.alive, self.events, self.day = set(range(len(self.roles))), [], 1
        self.phase, self.winner, self.reason = 'night_wolf', None, None
        self.potions = {'save': True, 'poison': True}
        self.last_guard = None
        self.pending, self.ballots, self.runoff = {}, {}, None
        self.queue = sorted(s for s in self.alive if self.roles[s] == 'wolf')
        self.emit('start', text=f'{len(self.roles)}位玩家入席，天黑请闭眼。')
        self.emit('phase', text='第 1 夜 · 狼人行动')

    def emit(self, kind, visibility='public', **data):
        event = dict(seq=len(self.events), day=self.day, phase=self.phase,
                     kind=kind, visibility=visibility, **data)
        self.events.append(event)
        return event

    @property
    def actor(self):
        return self.queue[0] if self.queue else None

    def visible_events(self, seat=None):
        return deepcopy([e for e in self.events if e['visibility'] == 'public'
                         or (seat is not None and e['visibility'] == seat)])

    def observation(self, seat):
        if type(seat) is not int or seat not in range(len(self.roles)):
            raise ValueError('Unknown seat')
        role = self.roles[seat]
        targets = sorted(self.alive - {seat})
        if self.phase == 'night_wolf':
            targets = [s for s in targets if self.roles[s] != 'wolf']
        elif self.phase == 'night_guard':
            targets = sorted(self.alive - ({self.last_guard} if self.last_guard is not None else set()))
        elif self.phase == 'vote' and self.runoff is not None:
            targets = sorted(set(self.runoff) - {seat})
        obs = dict(game_id=self.game_id, seat=seat, role=role, day=self.day, phase=self.phase,
                   alive=sorted(self.alive), players=deepcopy(self.lineup),
                   events=self.visible_events(seat), legal_targets=targets,
                   action_required=self.actor == seat, rules=_CONFIG.get('rules', '狼人数不少于好人即狼胜；白天平票复投一次。'))
        if role == 'wolf':
            obs['teammates'] = [s for s, r in enumerate(self.roles) if r == 'wolf' and s != seat]
        if role == 'witch' and self.phase == 'night_witch':
            obs['potions'] = dict(self.potions)
            obs['victim'] = self.pending.get('victim') if self.potions['save'] else None
            obs['can_save'] = self.potions['save'] and self.pending.get('victim') != seat
        return obs

    def view(self, seat=None, *, reveal=False):
        if seat is not None and (type(seat) is not int or seat not in range(len(self.roles))):
            raise ValueError('Unknown seat')
        full = reveal and self.winner is not None
        known = {seat} if seat is not None else set()
        if seat is not None and self.roles[seat] == 'wolf':
            known.update(s for s, r in enumerate(self.roles) if r == 'wolf')
        players = [dict(p, seat=s, alive=s in self.alive,
                        role=self.roles[s] if full or s in known else None)
                   for s, p in enumerate(self.lineup)]
        events = deepcopy(self.events) if full else self.visible_events(seat)
        if not full:
            for event in events:
                if event['phase'].startswith('night_'):
                    event['phase'] = 'night'
        return dict(game_id=self.game_id, day=self.day,
                    phase='night' if self.phase.startswith('night_') and not full else self.phase,
                    actor=self.actor if full or not self.phase.startswith('night_') or self.actor == seat else None,
                    players=players, winner=self.winner, reason=self.reason,
                    events=events,
                    view='replay' if full else 'public' if seat is None else f'seat-{seat}')

    def normalize(self, seat, action):
        obs = self.observation(seat)
        if not isinstance(action, dict):
            raise ValueError('Action must be an object')
        if self.phase == 'speech':
            text = action.get('speech')
            if not isinstance(text, str) or not text.strip() or len(text) > 600:
                raise ValueError('Speech requires 1..600 characters')
            return {'speech': text}
        if self.phase == 'night_witch':
            potion = action.get('potion', 'pass')
            if potion == 'pass':
                return {'potion': 'pass'}
            if potion == 'save' and obs['can_save'] and obs['victim'] is not None:
                return {'potion': 'save'}
            if potion == 'poison' and self.potions['poison']:
                target = action.get('target')
                if type(target) is int and target in obs['legal_targets']:
                    return {'potion': 'poison', 'target': target}
            raise ValueError('Unavailable potion or illegal target')
        target = action.get('target')
        if type(target) is not int or target not in obs['legal_targets']:
            raise ValueError('Target must be a legal living seat')
        return {'target': target}

    def fallback(self, seat):
        obs = self.observation(seat)
        if self.phase == 'speech':
            return {'speech': '本次决策未完成，暂不发表判断。'}
        if self.phase == 'night_witch':
            return {'potion': 'pass'}
        return {'target': min(obs['legal_targets'])}

    def submit(self, seat, action, *, fault=None, evidence=None):
        if self.winner is not None or seat != self.actor:
            raise ValueError('Not the active living player')
        try:
            valid = self.normalize(seat, action)
        except ValueError:
            valid, fault = self.fallback(seat), fault or 'invalid_action'
        if fault:
            self.emit('fault', visibility=seat, seat=seat, error=fault,
                      text=f'{seat + 1}号决策故障：{fault}；已使用合法回退。')
        self.emit('decision', visibility=seat, seat=seat, action=valid, evidence=evidence or {})
        self.queue.pop(0)
        if self.phase == 'speech':
            self.emit('speech', seat=seat, text=valid['speech'])
        elif self.phase == 'vote':
            self.ballots[seat] = valid['target']
        elif self.phase == 'night_wolf':
            self.pending[seat] = valid['target']
        elif self.phase == 'night_seer':
            self.pending['check'] = (seat, valid['target'])
        elif self.phase == 'night_guard':
            self.pending['guard'] = valid['target']
            self.last_guard = valid['target']
        elif self.phase == 'night_witch':
            self.pending['potion'] = valid
        if not self.queue:
            self.advance()

    def enter(self, phase, queue, text):
        self.phase, self.queue = phase, list(queue)
        # Night role phase names are restricted to the server/acting seat.
        if phase.startswith('night_'):
            for s in self.queue:
                self.emit('phase', visibility=s, text=text)
        else:
            self.emit('phase', text=text)
        if not self.queue and self.winner is None:
            self.advance()

    def advance(self):
        if self.phase == 'night_wolf':
            counts = Counter(v for k, v in self.pending.items() if type(k) is int)
            if counts:
                highest = max(counts.values())
                self.pending['victim'] = self.rng.choice(sorted(k for k, v in counts.items() if v == highest))
            self.enter('night_seer', [s for s in self.alive if self.roles[s] == 'seer'], '预言家查验')
        elif self.phase == 'night_seer':
            if 'guard' in self.roles:
                self.enter('night_guard', [s for s in self.alive if self.roles[s] == 'guard'], '守卫保护')
            else:
                self.enter('night_witch', [s for s in self.alive if self.roles[s] == 'witch'], '女巫用药')
        elif self.phase in {'night_guard', 'night_witch'}:
            potion, victim = self.pending.get('potion', {}), self.pending.get('victim')
            deaths = {victim} if victim is not None and self.pending.get('guard') != victim else set()
            if potion.get('potion') == 'save':
                deaths.discard(victim)
                self.potions['save'] = False
            elif potion.get('potion') == 'poison':
                deaths.add(potion['target'])
                self.potions['poison'] = False
            self.alive -= deaths
            self.emit('dawn', deaths=sorted(deaths), text='天亮了。' + ('昨夜平安。' if not deaths else '、'.join(str(s + 1) for s in sorted(deaths)) + '号出局。'))
            if 'check' in self.pending:
                seer, target = self.pending['check']
                if seer in self.alive:
                    self.emit('check', visibility=seer, target=target, wolf=self.roles[target] == 'wolf',
                              text=f'{target + 1}号是{"狼人" if self.roles[target] == "wolf" else "好人"}。')
            if not self.finish_if_won():
                self.enter('speech', sorted(self.alive), f'第 {self.day} 天 · 依次发言')
        elif self.phase == 'speech':
            self.ballots = {}
            self.enter('vote', sorted(self.alive), '放逐投票 · 所有选票提交后公开')
        elif self.phase == 'vote':
            counts = Counter(self.ballots.values())
            leaders = sorted(k for k, v in counts.items() if v == max(counts.values()))
            self.emit('votes', ballots=dict(self.ballots), text='本次投票已全部提交。')
            if len(leaders) > 1 and self.runoff is None:
                self.runoff, self.ballots = leaders, {}
                self.enter('vote', sorted(self.alive), '平票复投 · 仅可选择平票玩家')
                return
            if len(leaders) == 1:
                self.alive.remove(leaders[0])
                self.emit('exile', seat=leaders[0], text=f'{leaders[0] + 1}号被放逐。')
            else:
                self.emit('tie', text='再次平票，本日无人被放逐。')
            if self.finish_if_won():
                return
            if self.day >= self.max_days:
                self.end('draw', 'day_limit')
                return
            self.day += 1
            self.pending, self.runoff = {}, None
            self.emit('night', text=f'第 {self.day} 夜 · 天黑请闭眼。')
            self.enter('night_wolf', sorted(s for s in self.alive if self.roles[s] == 'wolf'), '狼人行动')

    def finish_if_won(self):
        wolves = sum(self.roles[s] == 'wolf' for s in self.alive)
        if wolves == 0:
            self.end('village', 'wolves_eliminated')
        elif wolves >= len(self.alive) - wolves:
            self.end('wolf', 'parity')
        return self.winner is not None

    def end(self, winner, reason):
        self.winner, self.reason, self.phase, self.queue = winner, reason, 'finished', []
        self.emit('end', winner=winner, reason=reason,
                  text={'wolf': '狼人阵营获胜', 'village': '好人阵营获胜', 'draw': '对局未分胜负'}[winner])

    def record(self):
        if self.winner is None:
            raise ValueError('Only finished games can publish full records')
        return dict(seed=self.seed, roles=list(self.roles), lineup=deepcopy(self.lineup),
                    winner=self.winner, reason=self.reason, events=deepcopy(self.events),
                    view=self.view(reveal=True))

