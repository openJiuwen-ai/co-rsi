# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import asyncio
import pytest

from corsi.agents.miniagent import materialize_benchmark
from corsi.agents.miniagent.conversation import MiniConversation
from tests.support.miniagent_http import provider


def test_native_conversations_keep_history_and_isolate_owners(tmp_path):
    async def scenario(model, requests):
        resources = materialize_benchmark(tmp_path / 'resources', profile='text')
        config = dict(source_dir=str(resources), llm=dict(model, model_api='chat_completions'), max_turns=2)
        first = MiniConversation(config, tmp_path / 'first')
        second = MiniConversation(config, tmp_path / 'second')
        workspace = tmp_path / 'work'
        workspace.mkdir()
        await first.ask('PRIVATE-FIRST-OWNER', working_dir=workspace, timeout=30)
        await first.ask('NEXT-TURN', working_dir=workspace, timeout=30)
        await second.ask('SECOND-OWNER', working_dir=workspace, timeout=30)
        assert first.session_id != second.session_id
        assert any(m.get('content') == 'PRIVATE-FIRST-OWNER' for m in requests[1]['messages'])
        assert any(m.get('role') == 'assistant' and m.get('content') == '42' for m in requests[1]['messages'])
        assert all(m.get('content') != 'PRIVATE-FIRST-OWNER' for m in requests[2]['messages'])
        await first.close()
        with pytest.raises(RuntimeError, match='closed'):
            await first.ask('AFTER-CLOSE', working_dir=workspace, timeout=30)
        await second.close()
        assert len(requests) == 3
    with provider() as (model, requests):
        asyncio.run(scenario(model, requests))


def test_cancelled_conversation_never_silently_starts_another_session(tmp_path, monkeypatch):
    from corsi.agents.miniagent import conversation
    calls = []
    class CancelledAgent:
        def __init__(self, *args, **kwargs):
            pass
        async def run(self, *args, **kwargs):
            calls.append('dispatch')
            raise asyncio.CancelledError()
    monkeypatch.setattr(conversation, 'MiniAgent', CancelledAgent)
    async def scenario():
        session = MiniConversation({}, tmp_path / 'session')
        sid = session.session_id
        with pytest.raises(asyncio.CancelledError):
            await session.ask('first', working_dir=tmp_path, timeout=1)
        with pytest.raises(RuntimeError, match='failed'):
            await session.ask('second', working_dir=tmp_path, timeout=1)
        assert session.session_id == sid and calls == ['dispatch']
        await session.close()
    asyncio.run(scenario())
