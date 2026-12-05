# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Budget validation, key redaction and interrupted native-run audit recovery."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from corsi.agents.liteagent import LiteAgent, materialize
from tests.support.liteagent_http import provider

_RUNTIME = """import asyncio
import json
import os
from urllib.request import Request, urlopen

async def run(question, llm_config, emit, **request):
    emit(dict(kind="run_start", question=question))
    body = dict(
        model=llm_config["model_name"],
        messages=[dict(role="user", content=question)],
    )
    with urlopen(Request(
        llm_config["base_url"] + "/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + llm_config["api_key"],
                 "Content-Type": "application/json"},
    )) as response:
        answer = json.load(response)["choices"][0]["message"]["content"]
    emit(dict(kind="assistant", content=answer))
    os.write(2, b"x" * (5 * 1024 * 1024))
    await asyncio.sleep(60)
"""


class AuditTests(unittest.IsolatedAsyncioTestCase):
    def source(self, root):
        source = materialize(root / "candidate")
        (source / "runtime/agent.py").write_text(_RUNTIME, encoding="utf-8")
        return source

    async def test_native_output_overflow_is_failed_and_recovers_audit(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.source(root)
            with provider() as (llm, requests):
                result = await LiteAgent(
                    {"source_dir": str(source), "timeout": 10, "llm": llm}
                ).run("audit")
            self.assertEqual(len(requests), 1)
            self.assertEqual(result.status, "error")
            self.assertIn("AgentOutputLimitExceeded", result.error_message)
            self.assertEqual(result.usage["model_calls"][0]["usage"]["total_tokens"], 6)
            self.assertTrue(result.usage["audit_recovered"])
            self.assertTrue(any(event["kind"] == "assistant" for event in result.trace_events))
            self.assertTrue(result.usage["interrupted"])


if __name__ == "__main__":
    unittest.main()
