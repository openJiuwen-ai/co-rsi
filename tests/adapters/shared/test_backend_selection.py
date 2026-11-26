# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Exercise the shipped runtime and real child processes against local HTTP only."""

import sys
import unittest

from corsi.adapters.shared.backends import create_target


class BuiltinTests(unittest.TestCase):
    def test_external_backend_is_selected_without_importing_its_framework(self):
        from corsi.agents.jiuwenswarm.runner import JiuwenSwarmAdapter

        target = create_target(
            {}, "jiuwenswarm", source_dir="external-source", python_executable="external-python"
        )
        self.assertIsInstance(target, JiuwenSwarmAdapter)
        self.assertEqual(target.python_executable, "external-python")
        self.assertNotIn("jiuwenswarm", sys.modules)

    def test_unknown_backend_fails_explicitly(self):
        with self.assertRaises(ValueError):
            create_target({}, "unavailable")


if __name__ == "__main__":
    unittest.main()
