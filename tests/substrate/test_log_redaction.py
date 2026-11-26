# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Budget validation, key redaction and interrupted native-run audit recovery."""

import json
import unittest

from corsi.substrate.telemetry.log_redaction import redact


class ValidationTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
