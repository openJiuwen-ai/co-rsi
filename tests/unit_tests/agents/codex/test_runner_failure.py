# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import asyncio
import json

from corsi.agents.codex import SEED
from corsi.agents.codex import runner


def test_timeout_is_nonempty_and_preserves_partial_native_events(tmp_path, monkeypatch):
    class TimeoutRun:
        stdout = json.dumps(dict(type='thread.started', thread_id='fixture')).encode() + b'\n'

        async def execute(self, *args, **kwargs):
            raise TimeoutError()
    monkeypatch.setattr(runner, 'ProcessRun', TimeoutRun)
    answer, steps, usage, error = asyncio.run(runner.CodexAdapter(dict(model_name='fixture',
        api_key='fixture-key', base_url='http://fixture.invalid', model_api='responses')).arun_task(SEED,
            'fixture', tmp_path))
    assert not answer and error.startswith('TimeoutError:') and usage.usage_unknown
    assert steps[0]['record'] == dict(type='thread.started', thread_id='fixture')
