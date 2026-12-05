# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Real native shell and filesystem alias regressions, without model requests."""

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch

from corsi.adapters.shared.backends import create_target
from corsi.adapters.workers.jiuwenswarm import JiuwenSwarmWorker
from corsi.adapters.workers.liteagent import LiteAgentWorker
from corsi.agents.liteagent import RESOURCES, AgentResult


class AliasTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Windows junction regression")
    def test_liteagent_target_rejects_junction_root_before_resolving(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            link = root / "candidate"
            from _winapi import CreateJunction

            CreateJunction(str(RESOURCES), str(link))
            working = root / "work"
            working.mkdir()
            with patch("corsi.agents.liteagent.runtime.process.execute_candidate") as agent:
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
        return (LiteAgentWorker({}), JiuwenSwarmWorker({}, source_dir=root))


if __name__ == "__main__":
    unittest.main()
