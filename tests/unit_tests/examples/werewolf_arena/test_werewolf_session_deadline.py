# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import asyncio
import json

import pytest

from adapters.benchmarks.games.werewolf.context.game.conversation import Conversation


def test_jiuwen_native_config_stays_fixed_while_turn_deadlines_change(tmp_path, monkeypatch):
    from corsi.adapters.workers.continuous_session.drivers.jiuwenswarm import (
        JiuwenSwarmSessionDriver,
    )
    calls = []

    async def run_turn(driver, turn, workspace, prompt_file, state):
        calls.append(turn)
        if len(calls) == 3:
            await asyncio.sleep(.2)
        (state / "receipt.json").write_text(
            json.dumps(dict(usage={}, history_evidence={}, lifecycle=[]))
        )
        return dict(
            native_session_id="one-native-session", answer='{"action":{"target":0},"memory":{}}'
        )

    monkeypatch.setattr(JiuwenSwarmSessionDriver, 'arun_turn', run_turn)

    async def scenario():
        session = Conversation('jiuwenswarm', 'player only', tmp_path / 'session',
                               dict(model_name='fixture', max_tokens=None))
        await session.ask('first', 10)
        await session.ask('second', 5)
        assert [call['driver']['timeout'] for call in calls] == [10, 10]
        assert calls[1]['previous_session_id'] == 'one-native-session'
        native = session.native_directory
        assert native != session.directory
        assert native.exists()
        assert calls[0]['directory'] == str(native)
        with pytest.raises(TimeoutError):
            await session.ask('third', .01)
        assert session.failed
        with pytest.raises(RuntimeError, match='failed'):
            await session.ask('no reset', 10)
        assert len(calls) == 3
        await session.close()
        assert not native.exists()
    asyncio.run(scenario())
