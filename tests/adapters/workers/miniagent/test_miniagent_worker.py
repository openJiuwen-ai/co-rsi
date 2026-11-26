# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Failed or out-of-scope staged edits must not reach the original checkout."""

import asyncio
import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory

from corsi.adapters.workers.miniagent import MiniAgentWorker
from corsi.adapters.workers.workspace.staging import ScopeSpec


class WorkerStagingTests(unittest.TestCase):
    def exercise(self, fail):
        from corsi.agents.miniagent import AgentResult

        async def execute(source, instruction, stage, config, **options):
            assert not (stage / "no_access.txt").exists()
            (stage / "editable.txt").write_text("new", encoding="utf-8")
            if fail:
                return AgentResult(status="error", error_message="Synthetic partial edit")
            (stage / "readonly.txt").write_text("unauthorized", encoding="utf-8")
            return AgentResult()

        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in ("editable.txt", "readonly.txt", "no_access.txt"):
                (root / name).write_text("original", encoding="utf-8")
            with (
                patch("corsi.agents.miniagent._execution.execute_candidate", execute),
                self.assertRaises((RuntimeError, ValueError)),
            ):
                asyncio.run(
                    MiniAgentWorker({}).aedit(
                        root,
                        "edit",
                        ScopeSpec(["editable.txt"], ["readonly.txt"], ["no_access.txt"]),
                    )
                )
            for name in ("editable.txt", "readonly.txt", "no_access.txt"):
                self.assertEqual((root / name).read_text(encoding="utf-8"), "original")

    def test_readonly_edit_rejects_whole_candidate(self):
        self.exercise(False)

    def test_model_failure_discards_partial_edit(self):
        self.exercise(True)


class WorkerAuditTests(unittest.TestCase):
    def worker(self, mode):
        from corsi.agents.miniagent import AgentResult

        async def execute(source, prompt, stage, config, **options):
            if options["enable_file_tools"]:
                (stage / "editable.txt").write_text("new", encoding="utf-8")
            if mode == "cancel":
                raise asyncio.CancelledError()
            if mode == "early_failure":
                raise RuntimeError("early test-secret")
            if mode == "readonly":
                (stage / "readonly.txt").write_text("bad", encoding="utf-8")
            records = [{"usage": {"prompt_tokens": 2, "completion_tokens": 1, "total_tokens": 3}}]
            return AgentResult(
                status="error" if mode == "failed" else "finished",
                output="reply test-secret",
                error_message="failure test-secret" if mode == "failed" else None,
                messages=[{"content": "message test-secret"}],
                usage={"model_calls": records},
                audit={"records": records},
            )

        patcher = patch("corsi.agents.miniagent._execution.execute_candidate", execute)
        patcher.start()
        self.addCleanup(patcher.stop)
        return MiniAgentWorker({"api_key": "test-secret"})

    def edit(self, mode):
        worker = self.worker(mode)
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in ("editable.txt", "readonly.txt"):
                (root / name).write_text("original", encoding="utf-8")
            if mode == "success":
                self.assertEqual(
                    asyncio.run(
                        worker.aedit(
                            root, "edit", ScopeSpec(["editable.txt"], ["readonly.txt"], [])
                        )
                    ),
                    ["editable.txt"],
                )
                self.assertEqual((root / "editable.txt").read_text(), "new")
            else:
                with self.assertRaises(
                    asyncio.CancelledError if mode == "cancel" else (RuntimeError, ValueError)
                ) as caught:
                    asyncio.run(
                        worker.aedit(
                            root, "edit", ScopeSpec(["editable.txt"], ["readonly.txt"], [])
                        )
                    )
                self.assertNotIn("test-secret", str(caught.exception))
                self.assertEqual((root / "editable.txt").read_text(), "original")
            self.assertEqual((root / "readonly.txt").read_text(), "original")
        self.assertEqual(len(worker.records), 1)
        record = worker.records[0]
        self.assertEqual(record["operation"], "edit")
        self.assertEqual(record["committed"], mode == "success")
        self.assertIn("editable.txt", record["staged_changed_paths"])
        return record

    def test_ask_record_and_return_are_redacted(self):
        worker = self.worker("success")
        self.assertEqual(asyncio.run(worker.aask("q")), "reply [REDACTED]")
        record = worker.records[0]
        self.assertEqual(record["operation"], "ask")
        self.assertFalse(record["committed"])
        self.assertNotIn("test-secret", str(record))
        self.assertFalse(record["usage"].usage_unknown)

    def test_failed_edit_keeps_partial_usage_without_writeback(self):
        record = self.edit("failed")
        self.assertEqual(record["usage"].total_tokens, 3)
        self.assertTrue(record["usage"].usage_unknown)
        self.assertNotIn("test-secret", str(record))

    def test_cancelled_edit_has_audit_without_observer(self):
        record = self.edit("cancel")
        self.assertTrue(record["cancelled"])
        self.assertTrue(record["usage"].usage_unknown)
        self.assertFalse(record["execution_completed"])

    def test_scope_rejection_is_not_reported_as_committed(self):
        record = self.edit("readonly")
        self.assertTrue(record["execution_completed"])
        self.assertEqual(record["changed_paths"], [])
        self.assertIn("readonly.txt", record["staged_changed_paths"])

    def test_successful_edit_records_actual_writeback(self):
        record = self.edit("success")
        self.assertEqual(record["changed_paths"], ["editable.txt"])
        self.assertEqual(record["written_paths"], ["editable.txt"])
        self.assertIn("editable.txt", record["changed_sha256"])

    def test_exception_before_observer_still_records_unknown_usage(self):
        worker = self.worker("early_failure")
        with self.assertRaises(RuntimeError) as caught:
            asyncio.run(worker.aask("q"))
        self.assertNotIn("test-secret", str(caught.exception))
        self.assertEqual(len(worker.records), 1)
        self.assertTrue(worker.records[0]["usage"].usage_unknown)
