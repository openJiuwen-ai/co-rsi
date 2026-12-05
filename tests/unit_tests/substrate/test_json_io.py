# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Atomic JSON publication under I/O failure."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from corsi.substrate.json_io import write_json_atomic


class ReportTests(unittest.TestCase):
    def test_failed_publication_preserves_previous_report(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "result.json"
            write_json_atomic(path, {"phase": "previous"})
            for operation in ("replace", "fsync"):
                with (
                    self.subTest(operation=operation),
                    patch(
                        "corsi.substrate.json_io.os." + operation,
                        side_effect=OSError("injected I/O fault"),
                    ),
                ):
                    with self.assertRaises(OSError):
                        write_json_atomic(path, {"phase": "next"})
                self.assertEqual(json.loads(path.read_text()), {"phase": "previous"})
                self.assertEqual(list(root.iterdir()), [path])
            with self.assertRaises(TypeError):
                write_json_atomic(path, {"bad": object()})
            with self.assertRaises(ValueError):
                write_json_atomic(path, {"bad": float("nan")})
            self.assertEqual(json.loads(path.read_text()), {"phase": "previous"})
            write_json_atomic(path, {"phase": "published"})
            self.assertEqual(json.loads(path.read_text()), {"phase": "published"})
