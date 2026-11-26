# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Accounting and resource containment regressions; local data, no model calls."""

import importlib.util
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import yaml

from corsi.agents.miniagent import RESOURCES, materialize

# Load only the pure workspace loader, without importing a candidate runtime.
spec = importlib.util.spec_from_file_location(
    "_audit_workspace", RESOURCES / "runtime/workspace.py"
)
workspace = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = workspace
spec.loader.exec_module(workspace)


class ResourceTests(unittest.TestCase):
    def test_invalid_resource_lists_and_schema_fail_before_candidate_import(self):
        cases = (
            ("tools", ["shell", "shell"]),
            ("tools", "shell"),
            ("skills", [{}]),
            ("prompts", []),
            ("config", []),
            ("schema", "wrong-name"),
        )
        for key, value in cases:
            with self.subTest(key=key), TemporaryDirectory() as temporary:
                candidate = materialize(Path(temporary) / "candidate")
                config = yaml.safe_load((candidate / "agent.yaml").read_text(encoding="utf-8"))
                if key == "config":
                    config = value
                elif key == "schema":
                    path = candidate / "tools/shell.py"
                    path.write_text(path.read_text().replace('"name": "shell"', f'"name": {value!r}', 1))
                else:
                    config[key] = value
                (candidate / "agent.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
                with (
                    patch.object(workspace, "_load_module") as loader,
                    self.assertRaises(ValueError),
                ):
                    workspace.load(candidate)
                loader.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "Windows junction regression")
    def test_windows_junction_is_rejected(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            outside = root / "outside"
            outside.mkdir()
            (outside / "system.md").write_text("harmless sentinel", encoding="utf-8")
            candidate = materialize(root / "candidate")
            link = candidate / "prompts/linked"
            subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(link), str(outside)],
                check=True,
                capture_output=True,
            )
            config = yaml.safe_load((candidate / "agent.yaml").read_text(encoding="utf-8"))
            config["prompts"]["system"] = "prompts/linked/system.md"
            (candidate / "agent.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
            with self.assertRaises(ValueError):
                workspace.load(candidate)
            with self.assertRaises(ValueError):
                materialize(root / "copy", candidate)

    def test_default_resources_still_load(self):
        with patch.object(sys, "path", [str(RESOURCES), *sys.path]):
            bundle = workspace.load(RESOURCES)
        self.assertIn("shell", bundle.tools)
        self.assertTrue(bundle.system_prompt)

    def test_prompt_escape_is_rejected_before_outside_read(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            outside = root / "outside.md"
            outside.write_text("harmless sentinel", encoding="utf-8")
            candidate = materialize(root / "candidate")
            config = yaml.safe_load((candidate / "agent.yaml").read_text(encoding="utf-8"))
            for value in (
                "../outside.md",
                str(outside),
                r"C:\outside.md",
                r"\outside.md",
                "prompts/../../outside.md",
            ):
                with self.subTest(value=value):
                    config["prompts"]["system"] = value
                    (candidate / "agent.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
                    with patch.object(Path, "read_text", side_effect=AssertionError("Outside read")):
                        with self.assertRaises(ValueError):
                            workspace.load(candidate)

    def test_each_configured_resource_category_rejects_traversal(self):
        with TemporaryDirectory() as temporary:
            candidate = materialize(Path(temporary) / "candidate")
            original = (candidate / "agent.yaml").read_text(encoding="utf-8")
            for category in ("skills", "tools", "rails", "sub_agents"):
                config = yaml.safe_load(original)
                config[category] = ["../../outside"]
                (candidate / "agent.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
                with self.subTest(category=category), self.assertRaises(ValueError):
                    workspace.load(candidate)
            config = yaml.safe_load(original)
            config["prompts"]["extract"] = "../outside.md"
            (candidate / "agent.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
            with self.assertRaises(ValueError):
                workspace.load(candidate)

    def test_linked_resource_is_rejected(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            outside = root / "outside.md"
            outside.write_text("harmless sentinel", encoding="utf-8")
            candidate = materialize(root / "candidate")
            path = candidate / "prompts/system.md"
            path.unlink()
            try:
                path.symlink_to(outside)
            except OSError:
                self.skipTest("Host does not permit symlink creation")
            with self.assertRaises(ValueError):
                workspace.load(candidate)


if __name__ == "__main__":
    unittest.main()
