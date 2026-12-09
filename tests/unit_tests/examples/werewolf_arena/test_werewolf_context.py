# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json


def test_native_player_sends_delta_in_the_actual_model_request(tmp_path, monkeypatch):
    import asyncio

    from adapters.benchmarks.games.werewolf.context.game import players
    from adapters.benchmarks.games.werewolf.context.game.game import LANES, Game
    from adapters.benchmarks.games.werewolf.context.game.players import Player
    from examples.werewolf_arena.src.seed import baseline
    from tests.support.liteagent_http import provider

    async def transform(product, method, payload, timeout):
        return payload if method == "prepare" else payload["answer"]

    monkeypatch.setattr(players, "transform", transform)

    def response(value):
        value["choices"][0]["message"]["content"] = json.dumps(dict(action=dict(target=0), memory=dict(suspect=0)))

    with provider(transform=response) as (config, requests):
        for key, name in [("api_key", "OPENAI_API_KEY"), ("base_url", "OPENAI_BASE_URL"), ("model_name", "MODEL_NAME")]:
            monkeypatch.setenv(name, config[key])

        async def scenario():
            lane = next(lane for lane in LANES if lane["backend"] == "liteagent")
            game = Game(1)
            game.phase = "vote"
            player = Player(lane, baseline(lane), mode="native", work=tmp_path)
            try:
                _, _, error = await player.decide(game.observation(2), 30)
                assert error is None
                game.emit("speech", seat=0, text="新增的公开证据")
                _, audit, error = await player.decide(game.observation(2), 30)
                assert error is None and audit["context_delivery"]["mode"] == "delta"
                assert audit["context_delivery"]["sent_events"] == 1
                assert audit["context_delivery"]["prompt_chars"] < audit["context_delivery"]["full_prompt_chars"]
            finally:
                await player.close()

        asyncio.run(scenario())
        assert len(requests) == 2
        messages = requests[1]["messages"]
        payload = json.loads(messages[-1]["content"].split("观察与内部工作记忆：\n", 1)[1])
        assert [event["text"] for event in payload["observation"]["events"]] == ["新增的公开证据"]
        assert "role" not in payload["observation"] and "players" not in payload["observation"]
        assert "memory" not in payload
        assert any("game_id" in row.get("content", "") for row in messages[:-1] if row["role"] == "user")
