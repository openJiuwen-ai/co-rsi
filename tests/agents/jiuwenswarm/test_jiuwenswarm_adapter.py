# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Offline error/protocol checks; these do not execute or simulate JiuwenSwarm."""

import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import yaml

from corsi.agents.jiuwenswarm.runner import (
    JiuwenSwarmAdapter,
    final_answer,
    load_agent_resources,
    parse_response,
    partial_response,
)


class ResourceTests(unittest.TestCase):
    def test_unsupported_model_options_are_rejected_instead_of_ignored(self):
        from corsi.adapters.workers.jiuwenswarm import JiuwenSwarmWorker

        for cls in (JiuwenSwarmAdapter, JiuwenSwarmWorker):
            for option, value in (
                ("model_api", "responses"),
                ("extra_body", {"top_k": 1}),
                ("reasoning_effort", "low"),
                ("llm_max_retries", 1),
                ("typo", "unsupported"),
            ):
                with (
                    self.subTest(cls=cls.__name__, option=option),
                    self.assertRaisesRegex(ValueError, "Unsupported JiuwenSwarm"),
                ):
                    cls({option: value}, source_dir="unused")

    def test_untracked_upstream_execution_file_is_rejected(self):
        from corsi.agents.jiuwenswarm import runner as module

        fake = SimpleNamespace(
            cleanup_error=None,
            process=SimpleNamespace(returncode=0),
            execute=AsyncMock(
                side_effect=[(b"pinned\n", b""), (b"", b""), (b"jiuwenswarm/shadow.py\n", b"")]
            ),
        )
        with patch.object(module, "ProcessRun", return_value=fake):
            with self.assertRaisesRegex(ValueError, "Untracked"):
                asyncio.run(module.verify_source(Path("source"), "pinned", ["jiuwenswarm"]))

    def test_loaded_upstream_modules_must_come_from_selected_sources(self):
        from corsi.agents.jiuwenswarm.runtime.entry import verify_origins

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            with patch.dict(
                os.environ,
                {
                    "CORSI_JIUWEN_SOURCE": str(root / "swarm"),
                    "CORSI_CORE_SOURCE": str(root / "core"),
                },
            ):
                for actual, rejected in (
                    (root / "swarm/jiuwenswarm/__init__.py", False),
                    (root / "other/jiuwenswarm/__init__.py", True),
                ):
                    modules = {
                        "jiuwenswarm": SimpleNamespace(__file__=str(actual)),
                        "openjiuwen.core": SimpleNamespace(
                            __file__=str(root / "core/openjiuwen/core/__init__.py")
                        ),
                    }
                    with patch(
                        "corsi.agents.jiuwenswarm.runtime.entry.sys",
                        SimpleNamespace(modules=modules),
                    ):
                        if rejected:
                            with self.assertRaisesRegex(
                                RuntimeError, "Unexpected upstream module origin"
                            ):
                                verify_origins()
                        else:
                            verify_origins()

    def validate(self, tools, skills, body=None):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "prompts").mkdir()
            (root / "prompts/system.md").write_text("Follow the public task.", encoding="utf-8")
            (root / "agent.yaml").write_text(
                yaml.safe_dump({"mode": "agent.work.normal", "tools": tools, "skills": skills}),
                encoding="utf-8",
            )
            if body is not None:
                (root / "skills/calibration").mkdir(parents=True)
                (root / "skills/calibration/SKILL.md").write_text(body, encoding="utf-8")
            return load_agent_resources(root, {"read_file"})

    def test_skill_traversal_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "distinct simple names"):
            self.validate(["read_file"], ["../hidden"])

    def test_missing_or_mismatched_skill_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Missing selected"):
            self.validate(["read_file"], ["calibration"])
        with self.assertRaisesRegex(ValueError, "front matter"):
            self.validate(
                ["read_file"], ["calibration"], "---\nname: other\ndescription: Example\n---\nBody"
            )

    def test_target_cannot_enable_write_or_shell(self):
        for tool in ("write_file", "bash"):
            with self.assertRaisesRegex(ValueError, "adapter policy"):
                self.validate([tool], [])

    def test_selected_skill_needs_reader(self):
        with self.assertRaisesRegex(ValueError, "require read_file"):
            self.validate(
                [], ["calibration"], "---\nname: calibration\ndescription: Example\n---\nBody"
            )


class ProtocolTests(unittest.TestCase):
    def test_invalid_json_tail_preserves_only_valid_prefix_usage(self):
        usage_event = self.record(
            type="event",
            sequence=0,
            event_type="chat.usage_metadata",
            payload={
                "metadata": {
                    "usage_metadata": {"input_tokens": 5, "output_tokens": 2, "total_tokens": 7}
                }
            },
        )
        bad_terminal = self.record(sequence=1, elapsed=float("nan"))
        text = "\n".join(map(json.dumps, (usage_event, bad_terminal)))
        with self.assertRaises(ValueError):
            parse_response(text, 0, "request")
        records, usage = partial_response(text, "request")
        self.assertEqual(len(records), 1)
        self.assertEqual(usage.total_tokens, 7)
        self.assertTrue(usage.usage_unknown)

    def test_malformed_usage_preserves_answer_and_received_usage_events(self):
        for billed in (None, "malformed", [1], True, {"input_tokens": 5, "output_tokens": "bad"}):
            event = self.record(
                type="event",
                sequence=0,
                event_type="chat.usage_metadata",
                payload={
                    "metadata": {
                        "usage_metadata": {"input_tokens": 5, "output_tokens": 2, "total_tokens": 7}
                    }
                },
            )
            answer = self.record(
                type="event", sequence=1, event_type="chat.final", payload={"content": "42"}
            )
            terminal = self.record(sequence=2, usage=billed)
            with self.subTest(usage=billed):
                _, records, usage = parse_response(
                    "\n".join(map(json.dumps, (event, answer, terminal))), 0, "request"
                )
                self.assertEqual(final_answer(records), "42")
                self.assertTrue(usage.usage_unknown)
                self.assertEqual(
                    (usage.prompt_tokens, usage.completion_tokens, usage.total_tokens), (5, 2, 7)
                )

    def test_interrupted_usage_is_preserved_but_unknown(self):
        rows = [
            {"event_type": "chat.llm_call_start", "payload": {}},
            {
                "event_type": "chat.usage_metadata",
                "payload": {
                    "metadata": {
                        "usage_metadata": {"input_tokens": 5, "output_tokens": 2, "total_tokens": 7}
                    }
                },
            },
            {"event_type": "chat.llm_call_start", "payload": {}},
        ]
        for index, row in enumerate(rows):
            row.update(
                type="event",
                sequence=index,
                request_id="request",
                schema_version="0.1",
                session_id="session",
            )
        records, usage = partial_response(
            "\n".join(json.dumps(row) for row in rows) + '\n{"truncated":', "request"
        )
        self.assertEqual(len(records), 3)
        self.assertEqual(usage.total_tokens, 7)
        self.assertEqual(usage.llm_calls, 2)
        self.assertEqual(usage.missing_usage_calls, 1)
        self.assertTrue(usage.usage_unknown)

    def test_partial_summary_is_not_added_twice(self):
        rows = [
            {
                "event_type": "chat.usage_metadata",
                "payload": {
                    "metadata": {
                        "usage_metadata": {"input_tokens": 5, "output_tokens": 2, "total_tokens": 7}
                    }
                },
            },
            {
                "event_type": "chat.usage_summary",
                "payload": {"usage": {"input_tokens": 5, "output_tokens": 2, "total_tokens": 7}},
            },
        ]
        for index, row in enumerate(rows):
            row.update(
                type="event",
                sequence=index,
                request_id="request",
                schema_version="0.1",
                session_id="session",
            )
        _, usage = partial_response("\n".join(json.dumps(row) for row in rows), "request")
        self.assertEqual(usage.total_tokens, 7)
        self.assertTrue(usage.usage_unknown)

    def test_final_answer_excludes_tool_preamble_and_keeps_final_tail(self):
        records = [
            {"event_type": "chat.delta", "payload": {"content": "I will read the Skill."}},
            {"event_type": "chat.tool_call", "payload": {}},
            {"event_type": "chat.delta", "payload": {"content": "ANSWER_"}},
            {"event_type": "chat.final", "payload": {"content": "TAIL"}},
        ]
        self.assertEqual(final_answer(records), "ANSWER_TAIL")
        self.assertEqual(records[0]["payload"]["content"], "I will read the Skill.")

    def record(self, **patch):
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
        row.update(patch)
        return row

    def test_summary_does_not_add_context_or_event_usage(self):
        event = self.record(type="event", event_type="context.usage", usage={"total_tokens": 999})
        terminal = self.record(sequence=1)
        _, _, usage = parse_response(json.dumps(event) + "\n" + json.dumps(terminal), 0, "request")
        self.assertEqual(usage.total_tokens, 12)
        self.assertFalse(usage.usage_unknown)

    def test_empty_usage_is_unknown(self):
        _, _, usage = parse_response(json.dumps(self.record(usage={})), 0, "request")
        self.assertTrue(usage.usage_unknown)

    def test_failed_zero_counters_are_not_a_verified_bill(self):
        _, _, usage = parse_response(
            json.dumps(
                self.record(
                    status="failed",
                    exit_code=1,
                    usage={
                        "input_tokens": 0,
                        "output_tokens": 0,
                        "total_tokens": 0,
                        "model_calls": 0,
                    },
                )
            ),
            1,
            "request",
        )
        self.assertTrue(usage.usage_unknown)

    def test_malformed_json_or_status_is_rejected(self):
        with self.assertRaises(ValueError):
            parse_response("{broken", 7, "request")
        with self.assertRaises(ValueError):
            parse_response(json.dumps(self.record(status="mystery")), 0, "request")
        with self.assertRaises(ValueError):
            parse_response(json.dumps(self.record(error={"code": "MODEL_ERROR"})), 0, "request")

    def test_missing_call_in_summary_is_unknown(self):
        start = self.record(type="event", event_type="chat.llm_call_start")
        terminal = self.record(
            sequence=1,
            usage={"input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "model_calls": 0},
        )
        _, _, usage = parse_response(json.dumps(start) + "\n" + json.dumps(terminal), 0, "request")
        self.assertTrue(usage.usage_unknown)

    def test_duplicate_terminal_or_identity_is_rejected(self):
        row = self.record()
        with self.assertRaises(ValueError):
            parse_response(json.dumps(row) + "\n" + json.dumps(row), 0, "request")
        with self.assertRaises(ValueError):
            parse_response(json.dumps(row), 0, "other")


class AdapterRecoveryTests(unittest.TestCase):
    def test_call_configuration_and_redaction_stay_fixed_during_preflight(self):
        import corsi.agents.jiuwenswarm.runner as module

        captured = []

        class FakeRun:
            cleanup_error = None

            def __init__(self):
                self.process = SimpleNamespace(returncode=0)
                self.stdout, self.stderr = b"", b""

            @property
            def state(self):
                return {
                    "scope_assigned": True,
                    "scope_closed": True,
                    "process_exited": True,
                    "cleanup_error": None,
                }

            async def execute(self, command, payload, **options):
                request = json.loads(payload)
                config = yaml.safe_load(
                    (Path(options["env"]["JIUWENSWARM_CONFIG_DIR"]) / "config.yaml").read_text(
                        encoding="utf-8"
                    )
                )
                captured.append((command, request, options, config))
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
                        "payload": {"content": options["env"]["CORSI_JIUWEN_KEY"]},
                    },
                    {
                        **identity,
                        "type": "result",
                        "sequence": 1,
                        "status": "completed",
                        "exit_code": 0,
                        "usage": {
                            "input_tokens": 5,
                            "output_tokens": 2,
                            "total_tokens": 7,
                            "model_calls": 1,
                        },
                    },
                ]
                self.stdout = "\n".join(map(json.dumps, rows)).encode()
                return self.stdout, b""

        with tempfile.TemporaryDirectory() as temporary:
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
            (candidate / "prompts/system.md").write_text("Answer", encoding="utf-8")
            working = root / "work"
            working.mkdir()
            original = {
                "api_key": "fake-old-key",
                "base_url": "http://127.0.0.1",
                "model_name": "fake-model",
                "max_tokens": 37,
            }
            adapter = module.JiuwenSwarmAdapter(
                original,
                source_dir=source,
                python_executable="original-python",
                max_turns=3,
                timeout=300,
                run_timeout=150,
                runs_root=root / "audit",
                agent_id="original-agent",
            )
            original["max_tokens"] = 0
            self.assertEqual(adapter.llm_config["max_tokens"], 37)

            async def change_defaults(*args, **kwargs):
                adapter.llm_config.update(api_key="fake-new-key", max_tokens=0)
                adapter.max_turns = 0
                adapter.timeout = 0.001
                adapter.run_timeout = 0
                adapter.preflight_timeout = 0.001
                adapter.source_dir = root / "missing-source"
                adapter.python_executable = "wrong-python"
                adapter.agent_id = "wrong-agent"
                adapter.runs_root = root / "wrong-audit"
                adapter.allowed_tools = frozenset({"shell"})

            with (
                patch.object(module, "verify_source", side_effect=change_defaults),
                patch.object(module, "ProcessRun", FakeRun),
            ):
                output, steps, usage, error = adapter.run_task(candidate, "test", working)
                self.assertIsNone(error)
                command, request, options, config = captured[0]
                self.assertEqual(
                    (
                        command[0],
                        request["max_turns"],
                        request["agent"]["name"],
                        request["timeout_seconds"],
                    ),
                    ("original-python", 3, "original-agent", 150),
                )
                self.assertGreater(options["timeout"], 0)
                self.assertLessEqual(options["timeout"], 300)
                client_config = config["models"]["defaults"][0]["model_client_config"]
                self.assertEqual(client_config["timeout"], 150)
                self.assertEqual(client_config["stream_first_chunk_timeout"], 135)
                self.assertEqual(client_config["stream_idle_timeout"], 120)
                self.assertEqual(options["env"]["CORSI_JIUWEN_KEY"], "fake-old-key")
                self.assertEqual(
                    config["models"]["defaults"][0]["model_config_obj"]["max_tokens"], 37
                )
                self.assertIs(config["react"]["enable_read_image_multimodal"], False)
                self.assertEqual(output, "[REDACTED]")
                self.assertTrue(all(step["agent_id"] == "original-agent" for step in steps))
                audit = next((root / "audit").glob("*/adapter_result.json")).read_text(
                    encoding="utf-8"
                )
                self.assertNotIn("fake-old-key", audit)
                self.assertFalse((root / "wrong-audit").exists())
                # Later calls validate the changed defaults and must fail before launch.
                _, _, _, next_error = adapter.run_task(candidate, "test", working)
                self.assertIsNotNone(next_error)
                self.assertEqual(len(captured), 1)


if __name__ == "__main__":
    unittest.main()
