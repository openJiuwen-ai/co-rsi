# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Portable operator checks: capabilities, Train projection, strict Gate."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from corsi.contracts.interfaces import OptimizeContext
from corsi.contracts.models import DiagnosisReport, ScopeSpec
from corsi.substrate.storage.scope_guard import ScopeGuard
from corsi.substrate.storage.snapshot_store import CandidateDirectory
from library.common.operators.optimize.native_agent import NativeOptimize


class WorkerPromptWritebackTests(unittest.TestCase):
    def model(self, complete=True):
        calls = []

        async def invoke(**kwargs):
            calls.append(kwargs)
            files = dict(kwargs.get("files", {}))
            if files:
                files["prompts/system.md"] = b"updated"
            return dict(
                output="diagnosis",
                files=files,
                error=None,
                records=[],
                agent_usage=dict(
                    complete=complete, usage=dict(input_tokens=4, output_tokens=2), call_count=1
                ),
            )

        return SimpleNamespace(invoke=invoke), calls

    def test_optimize_only_writes_prompt_and_rejects_incomplete_usage(self):
        for complete in (True, False):
            with self.subTest(complete=complete), TemporaryDirectory() as temporary:
                root = Path(temporary)
                (root / "prompts").mkdir()
                (root / "prompts/system.md").write_bytes(b"original")
                (root / "hidden.txt").write_bytes(b"private")
                candidate = CandidateDirectory(
                    root, "parent", ScopeGuard(ScopeSpec(("prompts/system.md",)))
                )
                model, calls = self.model(complete)
                ctx = OptimizeContext(call_id="one", config={}, model=model)
                if complete:
                    NativeOptimize().optimize(
                        candidate, DiagnosisReport("parent", "train only"), ctx
                    )
                else:
                    with self.assertRaises(ValueError):
                        NativeOptimize().optimize(
                            candidate, DiagnosisReport("parent", "train only"), ctx
                        )
                self.assertEqual(set(calls[0]["files"]), {"prompts/system.md"})
                self.assertEqual(
                    candidate.read_bytes("prompts/system.md"),
                    b"updated" if complete else b"original",
                )


if __name__ == "__main__":
    unittest.main()
