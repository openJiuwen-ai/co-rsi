# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Portable, model-free public CLI and packaged scenario behavior."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import yaml

from corsi.agents.assets import asset
from corsi.cli import main
from tests.support.harness import prepare


class AgentDeliveryTests(unittest.TestCase):
    def cli(self, *arguments):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(list(arguments))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_model_free_check_does_not_load_posix_kernel(self):
        from corsi.agents import environment

        expected = environment.tomllib.loads(asset("framework-project").read_text())["project"][
            "dependencies"
        ][0].split("==")[1]
        with patch.object(environment.importlib.metadata, "version", return_value=expected):
            code, output, _ = self.cli("agent", "check", "--format", "json")
        result = json.loads(output)
        self.assertEqual(result["model_calls"], 0)
        self.assertEqual(result["framework_openjiuwen"]["expected"], expected)
        self.assertEqual(code, 0 if result["ready"] else 1)

    def test_prepare_writes_relative_inputs_and_does_not_open_test(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "prepared"
            prepare(output)
            recipe = yaml.safe_load((output / "recipe.yaml").read_text())
            benchmark = recipe["evaluation"]["benchmark"]["config"]
            self.assertEqual(benchmark, dict(train="tasks/train.jsonl", val="tasks/val.jsonl"))
            self.assertEqual(
                sorted(path.name for path in (output / "tasks").iterdir()),
                ["train.jsonl", "val.jsonl"],
            )
            self.assertTrue((output / "source/runtime/agent.py").is_file())
            with self.assertRaises(FileExistsError):
                prepare(output)

    def test_preparation_uses_checked_managed_backend(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "prepared"
            metadata = dict(
                backend="jiuwenswarm",
                source_dir="/fixed/swarm",
                python_executable="/fixed/venv/bin/python",
            )
            with patch(
                "corsi.agents.jiuwenswarm.environment.check_environment", return_value=metadata
            ) as check:
                path = prepare(output, backend="jiuwenswarm", environment="profile")
            self.assertEqual(check.call_args.args, ("profile",))
            recipe = yaml.safe_load(path.read_text())
            self.assertEqual(recipe["worker"]["client"]["config"]["backend"], "jiuwenswarm")
            self.assertEqual(recipe["target"]["adapter"]["config"]["backend"], "jiuwenswarm")


if __name__ == "__main__":
    unittest.main()
