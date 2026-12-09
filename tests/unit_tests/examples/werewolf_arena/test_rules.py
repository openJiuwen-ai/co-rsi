# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import asyncio
import unittest
from collections import Counter

from adapters.benchmarks.games.werewolf.context.game.game import LANES, ROLES, Game
from examples.werewolf_arena.src.arena import schedule


def test_six_seats_three_backends_and_complete_role_rotation():
    assert len(ROLES) == len(LANES) == 6
    assert Counter(lane["backend"] for lane in LANES) == dict(jiuwenswarm=2, liteagent=2, codex=2)
    plans = schedule(42, 6)
    for lane in LANES:
        assignments = [p["roles"][[row["id"] for row in p["lineup"]].index(lane["id"])] for p in plans]
        assert Counter(assignments) == Counter(ROLES)


def test_guard_blocks_wolf_attack_and_cannot_repeat_or_leak():
    game = Game(1, roles=ROLES)
    game.submit(0, dict(target=4))
    game.submit(1, dict(target=4))
    game.submit(2, dict(target=0))
    assert game.phase == "night_guard"
    assert 3 in game.observation(3)["legal_targets"]  # Self-protection is legal.
    game.submit(3, dict(target=4))
    assert 4 in game.alive
    assert game.phase == "speech"
    assert all(e.get("action") != dict(target=4) for e in game.observation(5)["events"])
    game.phase, game.queue = "night_guard", [3]
    assert 4 not in game.observation(3)["legal_targets"]


class GameTests(unittest.TestCase):
    def game(self):
        from adapters.benchmarks.games.werewolf.context.game.game import LEGACY_ROLES

        lanes = [
            dict(id=f"{b}-{d}", backend=b, direction=d, name=d)
            for b in ("jiuwenswarm", "liteagent")
            for d in ("evidence", "modeling", "planning", "persuasion")
        ]
        return Game(7, roles=LEGACY_ROLES, lineup=lanes)

    def night(self, game, victim=4, check=0, potion=None):
        game.submit(0, {"target": victim})
        game.submit(1, {"target": victim})
        game.submit(2, {"target": check})
        game.submit(3, potion or {"potion": "pass"})

    def test_secrets_do_not_cross_player_observations_or_public_state(self):
        game = self.game()
        self.assertEqual(game.observation(0)["teammates"], [1])
        self.assertNotIn("teammates", game.observation(4))
        self.assertTrue(all(p["role"] is None for p in game.view()["players"]))
        self.assertIsNone(game.view()["actor"])
        game.submit(0, {"target": 4})
        self.assertFalse(any(e.get("seat") == 0 for e in game.visible_events(4)))
        game.submit(1, {"target": 4})
        game.submit(2, {"target": 1})
        game.submit(3, {"potion": "save"})
        self.assertIn(4, game.alive)
        self.assertEqual(len([e for e in game.observation(2)["events"] if e["kind"] == "check"]), 1)
        self.assertFalse(any(e["kind"] == "check" for e in game.observation(4)["events"]))
        self.assertTrue(all(p["role"] is None for p in game.view(reveal=True)["players"]))

    def test_witch_cannot_self_save_and_dying_seer_gets_no_result(self):
        game = self.game()
        self.night(game, victim=3, potion={"potion": "save"})
        self.assertNotIn(3, game.alive)
        self.assertTrue(game.potions["save"])
        self.assertTrue(any(e["kind"] == "fault" for e in game.events))
        game = self.game()
        self.night(game, victim=2)
        self.assertFalse(any(e["kind"] == "check" for e in game.events))
        with self.assertRaises(ValueError):
            game.submit(2, {"speech": "死人发言"})

    def test_witch_poison_and_kill_resolve_together(self):
        game = self.game()
        self.night(game, victim=4, potion={"potion": "poison", "target": 0})
        self.assertEqual(game.alive, {1, 2, 3, 5, 6, 7})
        self.assertFalse(game.potions["poison"])

    def test_simultaneous_ballots_and_one_runoff(self):
        game = self.game()
        self.night(game)
        while game.phase == "speech":
            game.submit(game.actor, {"speech": "先听大家的依据。"})
        voters = list(game.queue)
        # Seven votes: 3 each for seats 0/1, one for seat 2.
        choices = {0: 1, 1: 0, 2: 0, 3: 0, 5: 1, 6: 1, 7: 2}
        self.assertCountEqual(voters, choices)
        for index, seat in enumerate(voters):
            target = choices.get(seat)
            self.assertIsNotNone(target)
            if index == len(voters) - 1:
                self.assertFalse(any(e["kind"] == "votes" for e in game.visible_events()))
            game.submit(seat, {"target": target})
        self.assertEqual(game.runoff, [0, 1])
        self.assertEqual(sum(e["kind"] == "votes" for e in game.events), 1)
        for seat in list(game.queue):
            game.submit(seat, {"target": 1 if seat == 0 else 0})
        self.assertNotIn(0, game.alive)
        self.assertEqual(game.day, 2)

    def test_day_limit_and_wolf_win(self):
        game = self.game()
        game.alive = {0, 1, 2, 3}
        self.assertTrue(game.finish_if_won())
        self.assertEqual(game.winner, "wolf")
        game = self.game()
        game.alive -= {0, 1}
        self.assertTrue(game.finish_if_won())
        self.assertEqual(game.winner, "village")
        self.assertTrue(all(p["role"] for p in game.view(reveal=True)["players"]))
        game = self.game()
        game.max_days = 1
        self.night(game)
        while game.phase == "speech":
            game.submit(game.actor, {"speech": "依据不足。"})
        for seat in list(game.queue):
            game.submit(seat, {"target": 5 if seat != 5 else 6})
        self.assertEqual((game.winner, game.reason), ("draw", "day_limit"))

    def test_no_bool_or_out_of_range_action(self):
        game = self.game()
        game.submit(0, {"target": True})
        self.assertTrue(any(e["kind"] == "fault" for e in game.events))
        self.assertEqual(game.pending[0], 2)
        with self.assertRaises(ValueError):
            game.view(-1)


def test_six_rotations_have_equal_faction_weight(monkeypatch, tmp_path):
    from examples.werewolf_arena.src.managed import SEED

    monkeypatch.syspath_prepend(str(SEED))
    from adapters.benchmarks.games.werewolf.context.tools import match as entry

    monkeypatch.chdir(SEED)
    winner = ["wolf"]

    async def fake_play(plan, *args, **kwargs):
        return dict(
            seed=plan["seed"],
            products={},
            lineup=plan["lineup"],
            player_calls=0,
            winner=winner[0],
            reason="fixture",
            mode="preview",
            evaluation_kind=kwargs["evaluation_kind"],
            events=[],
        )

    monkeypatch.setattr(entry, "play", fake_play)

    async def scenario():
        ids = [lane["id"] for lane in LANES]
        for faction in ("wolf", "village"):
            winner[0] = faction
            scores = []
            for shift in range(6):
                result = await entry.match(
                    dict(
                        group=dict(order=ids[shift:] + ids[:shift], seed=42),
                        cohort=0,
                        output=str(tmp_path),
                        mode="preview",
                        decision_seconds=1,
                        game_seconds=1,
                    )
                )
                scores.append(result["metrics"])
            for lane in ids:
                assert sum(row[lane + ".balanced_win_rate"] for row in scores) / 6 == 0.5

    asyncio.run(scenario())


def test_local_probe_exposes_records_without_native_session_storage(monkeypatch, capsys, tmp_path):
    import json
    import runpy
    import shutil
    import sys
    from pathlib import Path
    from types import SimpleNamespace

    from examples.werewolf_arena.src.managed import CONTEXT, SEED

    shutil.copytree(SEED / "agents", tmp_path / "agents")
    shutil.copytree(CONTEXT, tmp_path / "context")
    created = []

    async def fake_match(request):
        output = Path(request["output"])
        created.append(output)
        (output / "private-session.json").write_text('{"session_id":"PRIVATE-NATIVE-ID"}')
        replay = dict(
            seed=1,
            roles=list(ROLES),
            lineup=LANES,
            winner="wolf",
            reason="fixture",
            events=[
                dict(
                    kind="decision", visibility=0, action=dict(target=4), evidence=dict(session_id="PRIVATE-NATIVE-ID")
                )
            ],
        )
        path = output / "replay.json"
        path.write_text(json.dumps(replay))
        return dict(replay=str(path), winner="wolf", development_metrics={LANES[0]["id"] + ".development_score": 1})

    monkeypatch.setitem(sys.modules, "context.tools.match", SimpleNamespace(match=fake_match))
    monkeypatch.setenv("CORSI_ACTIVE_AGENT", LANES[0]["id"])
    monkeypatch.chdir(tmp_path)
    runpy.run_path(str(tmp_path / "context/tools/probe.py"), run_name="__main__")
    output = capsys.readouterr().out
    result = json.loads(output)
    assert result["training_record"]["events"][0]["action"] == dict(target=4)
    assert "PRIVATE-NATIVE-ID" not in output and "replay" not in result
    assert all(not path.exists() for path in created)
