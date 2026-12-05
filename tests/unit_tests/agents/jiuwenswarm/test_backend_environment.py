# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Portable operator checks: capabilities, Train projection, strict Gate."""

import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

from corsi.adapters.workers.client import AgentClient


class NativeOperatorTests(unittest.TestCase):
    def model(self, complete=True):
        calls = []

        async def invoke(**kwargs):
            calls.append(kwargs)
            files = dict(kwargs.get("files", {}))
            if files:
                files["prompts/system.md"] = b"updated"
            return dict(
                output="diagnosis",
                files=files,
                error=None,
                records=[],
                agent_usage=dict(
                    complete=complete, usage=dict(input_tokens=4, output_tokens=2), call_count=1
                ),
            )

        return SimpleNamespace(invoke=invoke), calls

    def test_optional_backend_requires_independent_source_and_interpreter(self):
        with self.assertRaises(ValueError):
            AgentClient.normalize_config(dict(backend="jiuwenswarm", worker_execution="process"), base_dir=Path.cwd())
        config = AgentClient.normalize_config(
            dict(
                backend="jiuwenswarm",
                source_dir="fixed-source",
                python_executable="independent-python",
            ),
            base_dir=Path.cwd(),
        )
        self.assertTrue(Path(config["source_dir"]).is_absolute())

    def test_independent_venv_interpreter_path_is_not_dereferenced(self):
        config = AgentClient.normalize_config(
            dict(
                backend="jiuwenswarm", source_dir="fixed-source", python_executable=sys.executable
            ),
            base_dir=Path.cwd(),
        )
        self.assertEqual(config["python_executable"], os.path.abspath(sys.executable))


if __name__ == "__main__":
    unittest.main()
