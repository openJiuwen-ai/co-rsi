# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Consolidated atomic JSON publication, strict JSON validation, and secret log redaction contracts."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType
from unittest.mock import patch

from corsi.substrate.json_io import load_json_strict, write_json_atomic
from corsi.substrate.telemetry.log_redaction import redact


class ImmutableRedactionTests(unittest.TestCase):
    def test_redacts_immutable_nested_records(self):
        result = redact(MappingProxyType({"messages": ("secret-value",)}), ["secret-value"])
        self.assertEqual(result, {"messages": ["[REDACTED]"]})


class JsonIoTests(unittest.TestCase):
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


class LogRedactionTests(unittest.TestCase):
    def test_secret_keys_and_values_are_redacted_without_losing_collisions(self):
        values = {
            "fake-secret-a": {"fake-secret-b": "fake-secret-a"},
            "fake-secret-b": "other",
            "[REDACTED]": "existing",
        }
        result = redact(values, ["fake-secret-a", "fake-secret-b"])
        text = json.dumps(result)
        self.assertNotIn("fake-secret-a", text)
        self.assertNotIn("fake-secret-b", text)
        self.assertEqual(len(result), 3)
        self.assertIn("other", result.values())
        self.assertIn("existing", result.values())


class StrictJsonTests(unittest.TestCase):
    def test_protocol_json_rejects_duplicate_keys_and_nonfinite_values(self):
        for value in ('{"x":1,"x":2}', '{"x":NaN}', '{"x":Infinity}', '{"x":-Infinity}'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                load_json_strict(value)
        self.assertEqual(load_json_strict('{"x":1,"nested":{"y":null}}'), {"x": 1, "nested": {"y": None}})
