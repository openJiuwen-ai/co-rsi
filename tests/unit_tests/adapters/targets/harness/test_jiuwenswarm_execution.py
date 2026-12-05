# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Offline error/protocol checks; these do not execute or simulate JiuwenSwarm."""

import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import yaml

from corsi.agents.jiuwenswarm.runner import JiuwenSwarmAdapter


class ProtocolTests(unittest.TestCase):
    def record(self, **fields):
        row = {
            "type": "result",
            "schema_version": "0.1",
            "sequence": 0,
            "request_id": "request",
            "session_id": "session",
            "exit_code": 0,
            "status": "completed",
            "usage": {"input_tokens": 10, "output_tokens": 2, "total_tokens": 12, "model_calls": 1},
        }
        row.update(fields)
        return row

    def test_missing_candidate_does_not_launch_process(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            adapter = JiuwenSwarmAdapter({}, source_dir=root, python_executable="must-not-run")
            _, steps, usage, error = adapter.run_task(root / "missing", "task", root)
            self.assertIn("FileNotFoundError", error)
            self.assertEqual(steps, [])
            self.assertFalse(usage.usage_unknown)


class AdapterRecoveryTests(unittest.TestCase):
    def test_public_adapter_keeps_answer_with_bad_usage_or_protocol(self):
        import corsi.agents.jiuwenswarm.runner as module

        for status in ("completed", "invalid-status", "cancelled", "overflow"):

            class FakeRun:
                cleanup_error = None

                def __init__(self):
                    self.process = SimpleNamespace(returncode=0)
                    self.stdout, self.stderr = b"", b""
                    self.stdout_truncated = False

                @property
                def state(self):
                    return {
                        "scope_assigned": True,
                        "scope_closed": True,
                        "process_exited": True,
                        "cleanup_error": None,
                    }

                async def execute(self, command, payload, *, status=status, **options):
                    request = json.loads(payload)
                    identity = {
                        "schema_version": "0.1",
                        "request_id": request["request_id"],
                        "session_id": "local-test",
                    }
                    rows = [
                        {
                            **identity,
                            "type": "event",
                            "sequence": 0,
                            "event_type": "chat.final",
                            "payload": {"content": "42"},
                        },
                        {
                            **identity,
                            "type": "event",
                            "sequence": 1,
                            "event_type": "chat.usage_metadata",
                            "payload": {
                                "metadata": {
                                    "usage_metadata": {
                                        "input_tokens": 5,
                                        "output_tokens": 2,
                                        "total_tokens": 7,
                                    }
                                }
                            },
                        },
                        {
                            **identity,
                            "type": "result",
                            "sequence": 2,
                            "status": status,
                            "exit_code": 0,
                            "usage": "malformed",
                        },
                    ]
                    self.stdout = "\n".join(map(json.dumps, rows)).encode()
                    if status == "cancelled":
                        raise asyncio.CancelledError()
                    if status == "overflow":
                        self.stdout_truncated = True
                    return self.stdout, b""

            with self.subTest(status=status), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                source = root / "engine"
                (source / "jiuwenswarm/resources").mkdir(parents=True)
                template = {
                    "rsi": {},
                    "symphony": {"evolution": {"flow": {}}},
                    "react": {"evolution": {}, "ttse": {}},
                    "memory": {},
                    "task_memory": {},
                    "modes": {"agent": {"memory": {}}},
                    "auto_recap": {},
                }
                (source / "jiuwenswarm/resources/config.yaml").write_text(
                    yaml.safe_dump(template), encoding="utf-8"
                )
                candidate = root / "candidate"
                (candidate / "config").mkdir(parents=True)
                (candidate / "prompts").mkdir()
                (candidate / "agent.yaml").write_text(
                    "mode: agent.work.normal\ntools: []\nskills: []\n", encoding="utf-8"
                )
                (candidate / "config/config.yaml").write_text("{}", encoding="utf-8")
                (candidate / "prompts/system.md").write_text("Answer.", encoding="utf-8")
                working = root / "task"
                working.mkdir()
                with (
                    patch.object(module, "ProcessRun", FakeRun),
                    patch.object(module, "verify_source", new_callable=AsyncMock),
                ):
                    adapter = module.JiuwenSwarmAdapter(
                        {
                            "api_key": "local-key",
                            "base_url": "http://127.0.0.1",
                            "model_name": "local-model",
                        },
                        source_dir=source,
                    )
                    if status == "cancelled":
                        with self.assertRaises(asyncio.CancelledError) as caught:
                            adapter.run_task(candidate, "test", working)
                        output, steps, usage, error = caught.exception.target_result
                        audit = list(working.glob("jw_*/adapter_result.json"))
                        self.assertEqual(len(audit), 1)
                        self.assertEqual(
                            json.loads(audit[0].read_text(encoding="utf-8"))["usage"][
                                "total_tokens"
                            ],
                            7,
                        )
                    else:
                        output, steps, usage, error = adapter.run_task(candidate, "test", working)
                self.assertEqual(output, "42")
                self.assertEqual(usage.total_tokens, 7)
                self.assertTrue(usage.usage_unknown)
                self.assertEqual(sum(step["type"] == "upstream_record" for step in steps), 3)
                if status == "completed":
                    self.assertIsNone(error)
                else:
                    self.assertIsNotNone(error)


if __name__ == "__main__":
    unittest.main()
