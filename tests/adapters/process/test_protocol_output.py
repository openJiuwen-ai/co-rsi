# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Budget validation, key redaction and interrupted native-run audit recovery."""

import os
import sys
import unittest
from tempfile import TemporaryDirectory

from corsi.agents.miniagent import materialize
from corsi.substrate.process.supervision import ProcessRun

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

    async def test_protocol_output_limit_reaps_process_and_keeps_bounded_prefix(self):
        for fd in (1, 2):
            with self.subTest(fd=fd), TemporaryDirectory() as temporary:
                run = ProcessRun()
                with self.assertRaisesRegex(RuntimeError, "AgentOutputLimitExceeded"):
                    await run.execute(
                        [
                            sys.executable,
                            "-c",
                            f"import os,time; os.write({fd}, b'x'*100000); time.sleep(60)",
                        ],
                        b"",
                        cwd=temporary,
                        env=dict(os.environ),
                        timeout=5,
                        output_limit=128,
                        fail_on_output_limit=True,
                    )
                self.assertLessEqual(len(run.stdout), 128)
                self.assertLessEqual(len(run.stderr), 128)
                self.assertTrue(run.state["scope_closed"])
                self.assertTrue(run.state["process_exited"])
                self.assertIsNone(run.cleanup_error)


if __name__ == "__main__":
    unittest.main()
