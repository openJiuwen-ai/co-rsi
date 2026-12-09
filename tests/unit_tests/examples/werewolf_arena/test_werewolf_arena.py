# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Werewolf arena scheduling, player isolation and cleanup."""

import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from adapters.benchmarks.games.werewolf.context.game.game import LANES, ROLES, Game
from adapters.benchmarks.games.werewolf.context.game.harness import digest
from adapters.benchmarks.games.werewolf.context.game.players import Player
from examples.werewolf_arena.src.arena import evaluate, play, schedule
from examples.werewolf_arena.src.seed import baseline


class ArenaTests(unittest.TestCase):
    def test_parallel_game_failure_waits_for_other_decision_cleanup(self):
        from corsi.substrate.evaluation.evaluator import ExecutionUncertain

        async def run():
            active, cleaned = [], []
            both_started = asyncio.Event()

            async def decide(player, obs, timeout):
                active.append(obs["seat"])
                if len(active) == 1:
                    await both_started.wait()
                    raise ExecutionUncertain("test owned failure")
                both_started.set()
                try:
                    await asyncio.Event().wait()
                finally:
                    cleaned.append(obs["seat"])

            from adapters.benchmarks.games.werewolf.context.game.arena import Player as ArenaPlayer

            with tempfile.TemporaryDirectory() as tmp, patch.object(ArenaPlayer, "decide", decide):
                with self.assertRaises(ExecutionUncertain):
                    await play(schedule(3, 6)[0], work=Path(tmp), mode="native")
                self.assertEqual(len(active), 2)
                self.assertEqual(len(cleaned), 1)
                self.assertFalse((Path(tmp) / "replay.json").exists())

        asyncio.run(asyncio.wait_for(run(), timeout=5))

    def test_reused_native_training_game_replays_and_does_not_reuse_scores(self):
        from adapters.benchmarks.games.werewolf.context.game.harness import publish
        from adapters.benchmarks.games.werewolf.context.game.players import preview_action
        from examples.werewolf_arena.src.optimize import reuse_training_history

        products = {lane["id"]: baseline(lane) for lane in LANES}
        game = Game(42, roles=ROLES)
        while game.winner is None:
            seat = game.actor
            game.submit(
                seat,
                preview_action(game.observation(seat), game.lineup[seat]["direction"]),
                evidence={"backend": game.lineup[seat]["backend"], "error": None},
            )
        record = dict(game.record(), mode="native", products={k: digest(v) for k, v in products.items()})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            publish(root / "replay.json", record)
            self.assertEqual(len(reuse_training_history(root / "replay.json", root / "history", products)), 1)
            import gzip

            compressed = root / "compressed/replay.json.gz"
            compressed.parent.mkdir()
            compressed.write_bytes(gzip.compress((root / "replay.json").read_bytes()))
            self.assertEqual(len(reuse_training_history(compressed.parent, root / "compressed-history", products)), 1)
            report = json.loads((root / "history/report.json").read_text())
            self.assertFalse(report["formal_scores_reused"])
            self.assertEqual(report["kind"], "reused_training_history")
            publish(root / "wrong.json", dict(record, winner="wolf" if record["winner"] != "wolf" else "village"))
            with self.assertRaisesRegex(ValueError, "does not reproduce"):
                reuse_training_history(root / "wrong.json", root / "rejected", products)
            publish(root / "preview.json", dict(record, mode="preview"))
            with self.assertRaisesRegex(ValueError, "native players"):
                reuse_training_history(root / "preview.json", root / "rejected", products)

    def test_parallel_matches_preserve_plan_order_and_bound(self):
        async def run(output):
            active = peak = 0
            completed = []
            second_finished = asyncio.Event()
            workers_active = asyncio.Event()

            async def match(plan, products, **kwargs):
                nonlocal active, peak
                active += 1
                peak = max(peak, active)
                try:
                    index = plan["index"]
                    if active == 3:
                        workers_active.set()
                    await workers_active.wait()
                    await asyncio.sleep(0)
                    if index == 0:
                        await second_finished.wait()
                    game = Game(plan["seed"], roles=plan["roles"], lineup=plan["lineup"])
                    game.end("village", "fixture")
                    completed.append(index)
                    if index == 1:
                        second_finished.set()
                    return dict(game.record(), plan_index=index, mode="preview")
                finally:
                    active -= 1

            products = {lane["id"]: baseline(lane) for lane in LANES}
            with patch("examples.werewolf_arena.src.arena.play", match):
                records, scores = await evaluate(schedule(42)[:4], products, output, workers=3)
            self.assertLess(completed.index(1), completed.index(0))
            self.assertEqual([row["plan_index"] for row in records], [0, 1, 2, 3])
            self.assertEqual((active, peak), (0, 3))
            self.assertTrue(all(score["complete"] for score in scores.values()))

        with tempfile.TemporaryDirectory() as tmp:
            asyncio.run(asyncio.wait_for(run(Path(tmp)), timeout=5))

    def test_parallel_match_failure_waits_for_siblings(self):
        async def run(output):
            sibling_started = asyncio.Event()
            cleaned = []

            async def match(plan, products, **kwargs):
                if plan["index"] == 0:
                    await sibling_started.wait()
                    raise RuntimeError("fixture infrastructure failure")
                sibling_started.set()
                try:
                    await asyncio.Event().wait()
                finally:
                    cleaned.append(plan["index"])

            products = {lane["id"]: baseline(lane) for lane in LANES}
            with patch("examples.werewolf_arena.src.arena.play", match):
                with self.assertRaisesRegex(RuntimeError, "fixture infrastructure failure"):
                    await evaluate(schedule(42)[:2], products, output, workers=2)
            self.assertEqual(cleaned, [1])

        with tempfile.TemporaryDirectory() as tmp:
            asyncio.run(asyncio.wait_for(run(Path(tmp)), timeout=5))

    def test_native_player_keeps_memory_in_its_own_seat(self):
        from adapters.benchmarks.games.werewolf.context.game import players

        async def run(work):
            game = Game(7, roles=ROLES)
            game.phase, game.queue = "speech", [4]
            observation = game.observation(4)
            player = Player(LANES[0], baseline(LANES[0]), mode="native", work=work / "a")
            other = Player(LANES[4], baseline(LANES[4]), mode="native", work=work / "b")
            answer = {"action": {"speech": "hello"}, "memory": {"own": 4}}
            player.conversation = AsyncMock()
            player.conversation.ask.return_value = (json.dumps(answer), {"error": None})
            with patch.object(players, "transform", side_effect=[{"observation": observation}, answer]):
                action, _, fault = await player.decide(observation, 10)
            self.assertIsNone(fault)
            self.assertEqual(action, answer["action"])
            self.assertEqual(player.memory, {"own": 4})
            self.assertEqual(other.memory, {})

        with tempfile.TemporaryDirectory() as tmp:
            asyncio.run(run(Path(tmp)))

    def test_uncertain_native_cleanup_stops_instead_of_falling_back(self):
        from adapters.benchmarks.games.werewolf.context.game import players
        from corsi.substrate.evaluation.evaluator import ExecutionUncertain

        with tempfile.TemporaryDirectory() as tmp:
            player = Player(LANES[0], baseline(LANES[0]), mode="native", work=Path(tmp))
            player.conversation = AsyncMock()
            player.conversation.ask.side_effect = ExecutionUncertain("Owned process cleanup unconfirmed")
            observation = Game(7, roles=ROLES).observation(0)
            with patch.object(players, "transform", return_value={"observation": observation}):
                with self.assertRaises(ExecutionUncertain):
                    asyncio.run(player.decide(observation, 10))


if __name__ == "__main__":
    unittest.main()
