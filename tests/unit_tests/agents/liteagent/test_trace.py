# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Trace redaction preserves nested key collisions."""

import json
import unittest
from io import StringIO

from corsi.agents.liteagent.runtime.audit import TaskAudit


class ReportTests(unittest.TestCase):
    def test_persisted_trace_preserves_nested_redacted_key_collisions(self):
        stream = StringIO()
        audit = TaskAudit(stream, ["fake-one", "fake-two"])
        frame = (
            json.dumps(
                {
                    "event": {
                        "kind": "fixture",
                        "data": {
                            "fake-one": {"fake-one": "first", "fake-two": "second"},
                            "fake-two": "third",
                            "[REDACTED]": "fourth",
                        },
                    }
                }
            ).encode()
            + b"\n"
        )
        audit.receive(frame[:20])
        self.assertEqual(stream.getvalue(), "")
        audit.receive(frame[20:])
        text = stream.getvalue()
        self.assertNotIn("fake-one", text)
        self.assertNotIn("fake-two", text)
        data = json.loads(text)["data"]
        self.assertEqual(len(data), 3)
        self.assertEqual(set(data["[REDACTED]"].values()), {"first", "second"})
        self.assertIn("third", data.values())
        self.assertIn("fourth", data.values())
