# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Packaged Harness preparation files and selected backend binding."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from tests.unit_tests.agents.smoke_recipe import prepare


class AgentDeliveryTests(unittest.TestCase):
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
