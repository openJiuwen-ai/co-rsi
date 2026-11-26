# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Exercise the shipped runtime and real child processes against local HTTP only."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from corsi.adapters.shared.backends import create_target
from tests.support.miniagent_http import provider


class BuiltinTests(unittest.TestCase):
    def test_default_target_runs_shipped_runtime_and_preserves_usage(self):
        with provider() as (llm, requests), TemporaryDirectory() as temporary:
            target = create_target(llm, timeout=30)
            output, steps, usage, error = target.run_task(None, "What is 17 + 25?", Path(temporary))
            self.assertEqual(
                (output, error, usage.total_tokens, usage.llm_calls), ("42", None, 6, 1)
            )
            self.assertFalse(usage.usage_unknown)
            self.assertTrue(steps)
            self.assertEqual(len(requests), 1)
            names = [tool["function"]["name"] for tool in requests[0].get("tools", [])]
            self.assertNotIn("write_file", names)
            self.assertNotIn("list_files", names)
            self.assertNotIn("## Editing workspace", requests[0]["messages"][0]["content"])


if __name__ == "__main__":
    unittest.main()
