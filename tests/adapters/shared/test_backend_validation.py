# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Budget validation, key redaction and interrupted native-run audit recovery."""

import unittest
from unittest.mock import patch

from corsi.adapters.shared.backends import create_target, create_worker
from corsi.agents.miniagent import MiniAgent


class ValidationTests(unittest.TestCase):
    def test_invalid_options_fail_before_agent_process_creation(self):
        cases = [{"max_turns": value} for value in (0, -1, True, "3")]
        cases += [{"timeout": value} for value in (0, -1, False, float("inf"), float("nan"))]
        cases += [
            {"llm": {key: value}}
            for key in ("max_tokens", "llm_max_retries")
            for value in (0, -1, True, "5")
        ]
        cases += [{"llm": {"model_api": value}} for value in ("invalid", None, [], True)]
        with patch("corsi.agents.miniagent._execution.ProcessRun") as process:
            for config in cases:
                with self.subTest(config=config), self.assertRaises(ValueError):
                    MiniAgent(config)
            process.assert_not_called()
        for factory in (create_target, create_worker):
            for backend in ("miniagent", "jiuwenswarm"):
                options = {"source_dir": "unused"} if backend == "jiuwenswarm" else {}
                with (
                    self.subTest(factory=factory.__name__, backend=backend),
                    self.assertRaises(ValueError),
                ):
                    factory({}, backend, max_turns=0, **options)


if __name__ == "__main__":
    unittest.main()
