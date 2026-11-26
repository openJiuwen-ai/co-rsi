# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Real native shell and filesystem alias regressions, without model requests."""

import os
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch

from corsi.adapters.shared.backends import create_target
from corsi.adapters.workers.jiuwenswarm import JiuwenSwarmWorker
from corsi.adapters.workers.miniagent import MiniAgentWorker
from corsi.agents.miniagent import RESOURCES, AgentResult


class AliasTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Windows junction regression")
    def test_miniagent_target_rejects_junction_root_before_resolving(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            link = root / "candidate"
            subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(link), str(RESOURCES)],
                check=True,
                capture_output=True,
            )
            working = root / "work"
            working.mkdir()
            with patch("corsi.agents.miniagent._execution.execute_candidate") as agent:
                agent.return_value.run = AsyncMock(
                    return_value=AgentResult(
                        output="42",
                        usage={
                            "model_calls": [
                                {
                                    "usage": {
                                        "prompt_tokens": 4,
                                        "completion_tokens": 2,
                                        "total_tokens": 6,
                                    }
                                }
                            ]
                        },
                    )
                )
                _, _, _, error = create_target({}).run_task(link, "Answer", working)
                self.assertIsNotNone(error)
                self.assertIn("junction", error)
                agent.assert_not_called()

    def workers(self, root):
        return (MiniAgentWorker({}), JiuwenSwarmWorker({}, source_dir=root))


if __name__ == "__main__":
    unittest.main()
