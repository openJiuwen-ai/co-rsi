# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Offline staging failures; synthetic backends are not JiuwenSwarm acceptance."""

import asyncio
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from corsi.adapters.workers.jiuwenswarm import JiuwenSwarmWorker
from corsi.adapters.workers.workspace.staging import ScopeSpec


class WorkerStagingTests(unittest.TestCase):
    def test_cancelled_worker_retains_target_audit_before_temp_cleanup(self):
        async def interrupted(adapter, *args, **kwargs):
            destination = adapter.runs_root / "owned"
            destination.mkdir(parents=True)
            (destination / "adapter_result.json").write_text(
                json.dumps(
                    {
                        "usage": {
                            "prompt_tokens": 5,
                            "completion_tokens": 2,
                            "total_tokens": 7,
                            "llm_calls": 2,
                            "missing_usage_calls": 1,
                            "usage_unknown": True,
                        },
                        "records": [],
                        "lifecycle": {"process_exited": True},
                    }
                ),
                encoding="utf-8",
            )
            raise asyncio.CancelledError()

        worker = JiuwenSwarmWorker({}, source_dir=Path.cwd())
        with patch(
            "corsi.adapters.workers.jiuwenswarm.JiuwenSwarmAdapter.arun_task",
            new=interrupted,
        ):
            with self.assertRaises(asyncio.CancelledError):
                asyncio.run(worker.aask("synthetic cancellation"))
        self.assertEqual(worker.records[0]["usage"].total_tokens, 7)
        self.assertTrue(worker.records[0]["usage"].usage_unknown)
        self.assertTrue(worker.records[0]["audit_recovered"])
        self.assertFalse(worker.records[0]["committed"])

    def test_cancellation_does_not_write_back_partial_edit(self):
        async def exercise():
            ready = asyncio.Event()

            class Worker(JiuwenSwarmWorker):
                async def _invoke(self, prompt, stage=None, record=None):
                    (stage / "editable.txt").write_text("partial", encoding="utf-8")
                    ready.set()
                    await asyncio.Event().wait()

            with TemporaryDirectory() as temporary:
                root = Path(temporary)
                (root / "editable.txt").write_text("original", encoding="utf-8")
                task = asyncio.create_task(
                    Worker({}, source_dir=root).aedit(
                        root, "edit", ScopeSpec(["editable.txt"], [], [])
                    )
                )
                await asyncio.wait_for(ready.wait(), 2)
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
                self.assertEqual((root / "editable.txt").read_text(), "original")

        asyncio.run(exercise())

    def exercise(self, action):
        class Worker(JiuwenSwarmWorker):
            async def _invoke(self, prompt, stage=None, record=None):
                self_test.assertFalse((stage / "no_access.txt").exists())
                (stage / "editable.txt").write_text("changed", encoding="utf-8")
                if action == "failure":
                    raise RuntimeError("synthetic backend failure")
                if action == "readonly":
                    (stage / "readonly.txt").write_text("out of scope", encoding="utf-8")
                if action == "create":
                    (stage / "created.txt").write_text("not permitted", encoding="utf-8")
                return "done"

        self_test = self
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in ("editable.txt", "readonly.txt", "no_access.txt"):
                (root / name).write_text("original", encoding="utf-8")
            worker = Worker({}, source_dir=root)
            scope = ScopeSpec(["editable.txt"], ["readonly.txt"], ["no_access.txt"])
            if action == "success":
                self.assertEqual(asyncio.run(worker.aedit(root, "edit", scope)), ["editable.txt"])
                self.assertEqual((root / "editable.txt").read_text(), "changed")
            else:
                with self.assertRaises((ValueError, RuntimeError)):
                    asyncio.run(worker.aedit(root, "edit", scope))
                self.assertEqual((root / "editable.txt").read_text(), "original")
            self.assertEqual((root / "readonly.txt").read_text(), "original")
            self.assertEqual((root / "no_access.txt").read_text(), "original")

    def test_failed_backend_discards_partial_edit(self):
        self.exercise("failure")

    def test_readonly_edit_discards_all_changes(self):
        self.exercise("readonly")

    def test_creation_is_rejected(self):
        self.exercise("create")

    def test_only_editable_diff_is_written_back(self):
        self.exercise("success")


class WorkerAuditTests(unittest.TestCase):
    def test_early_adapter_exception_is_recorded_and_redacted(self):
        async def fail(*args, **kwargs):
            raise OSError("synthetic test-secret")

        worker = JiuwenSwarmWorker({"api_key": "test-secret"}, source_dir=Path.cwd())
        with patch("corsi.adapters.workers.jiuwenswarm.JiuwenSwarmAdapter.arun_task", fail):
            with self.assertRaises(RuntimeError) as caught:
                asyncio.run(worker.aask("q"))
        self.assertNotIn("test-secret", str(caught.exception))
        self.assertEqual(len(worker.records), 1)
        record = worker.records[0]
        self.assertEqual(record["operation"], "ask")
        self.assertTrue(record["usage"].usage_unknown)
        self.assertFalse(record["execution_completed"])
        self.assertFalse(record["committed"])
        self.assertNotIn("test-secret", record["error"])

    def exercise_edit(self, mode):
        from corsi.substrate.metering.external_usage import UsageStats

        with TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            for name in ("a.txt", "b.txt", "readonly.txt"):
                (root / name).write_text("original")

            async def backend(adapter, harness, prompt, stage):
                (stage / "a.txt").write_text("new-a")
                (stage / "b.txt").write_text("new-b")
                if mode == "readonly":
                    (stage / "readonly.txt").write_text("bad")
                if mode == "cancel":
                    raise asyncio.CancelledError()
                return "done", [], UsageStats(total_tokens=3, llm_calls=1), None

            write = Path.write_bytes

            def injected_write(path, content):
                if mode == "io_failure" and path == root / "b.txt":
                    raise OSError("disk test-secret")
                return write(path, content)

            worker = JiuwenSwarmWorker({"api_key": "test-secret"}, source_dir=root)
            with (
                patch(
                    "corsi.adapters.workers.jiuwenswarm.JiuwenSwarmAdapter.arun_task",
                    backend,
                ),
                patch.object(Path, "write_bytes", injected_write),
            ):
                if mode == "success":
                    self.assertEqual(
                        asyncio.run(
                            worker.aedit(
                                root, "edit", ScopeSpec(["a.txt", "b.txt"], ["readonly.txt"], [])
                            )
                        ),
                        ["a.txt", "b.txt"],
                    )
                else:
                    with self.assertRaises(
                        asyncio.CancelledError if mode == "cancel" else (RuntimeError, ValueError)
                    ) as caught:
                        asyncio.run(
                            worker.aedit(
                                root, "edit", ScopeSpec(["a.txt", "b.txt"], ["readonly.txt"], [])
                            )
                        )
                    self.assertNotIn("test-secret", str(caught.exception))
            self.assertEqual(len(worker.records), 1)
            record = worker.records[0]
            self.assertEqual(record["committed"], mode == "success")
            self.assertEqual((root / "readonly.txt").read_text(), "original")
            if mode == "io_failure":
                self.assertEqual((root / "a.txt").read_text(), "new-a")
                self.assertEqual((root / "b.txt").read_text(), "original")
            elif mode != "success":
                self.assertEqual((root / "a.txt").read_text(), "original")
            return record

    def test_rejected_edit_records_error_and_staging(self):
        record = self.exercise_edit("readonly")
        self.assertTrue(record["execution_completed"])
        self.assertIsNotNone(record["error"])
        self.assertIn("readonly.txt", record["staged_changed_paths"])
        self.assertEqual(record["written_paths"], [])

    def test_partial_writeback_is_reported_without_claiming_commit(self):
        record = self.exercise_edit("io_failure")
        self.assertTrue(record["partial_writeback"])
        self.assertEqual(record["written_paths"], ["a.txt"])
        self.assertEqual(record["changed_paths"], [])
        self.assertNotIn("test-secret", record["error"])

    def test_cancel_keeps_staged_diff_and_single_audit(self):
        record = self.exercise_edit("cancel")
        self.assertTrue(record["cancelled"])
        self.assertTrue(record["usage"].usage_unknown)
        self.assertEqual(record["staged_changed_paths"], ["a.txt", "b.txt"])

    def test_success_records_written_paths_and_completion(self):
        record = self.exercise_edit("success")
        self.assertTrue(record["execution_completed"])
        self.assertIsNone(record["error"])
        self.assertEqual(record["changed_paths"], record["written_paths"])
