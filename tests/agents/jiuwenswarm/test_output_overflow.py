# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Budget validation, key redaction and interrupted native-run audit recovery."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from corsi.agents.miniagent import MiniAgent, materialize

_RUNTIME = """import asyncio,json
from pathlib import Path
async def run(**request):
    root=Path(request['runs_root'])/'run_fixture'
    root.mkdir(parents=True)
    events=[{'kind':'run_start','question':request['question']},
            {'kind':'model_usage','role':'primary','turn':1,'usage':{'prompt_tokens':3,'completion_tokens':2,'total_tokens':5}},
            {'kind':'assistant','content':'observed audit-key'}]
    (root/'trace.jsonl').write_text(''.join(json.dumps(event)+'\\n' for event in events)+'{"incomplete":',encoding='utf-8')
    if request.get('working_dir'):
        (Path(request['working_dir'])/'ready').write_text('ready')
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
            runtime = source / "runtime/agent.py"
            runtime.write_text(
                _RUNTIME.replace(
                    "await asyncio.sleep(60)",
                    "import os; os.write(2, b'x' * (5 * 1024 * 1024)); await asyncio.sleep(60)",
                ),
                encoding="utf-8",
            )
            result = await MiniAgent({"source_dir": str(source), "timeout": 10}).run("audit")
            self.assertEqual(result.status, "error")
            self.assertIn("AgentOutputLimitExceeded", result.error_message)
            self.assertEqual(result.usage["model_calls"][0]["usage"]["total_tokens"], 5)
            self.assertTrue(result.usage["interrupted"])


if __name__ == "__main__":
    unittest.main()
