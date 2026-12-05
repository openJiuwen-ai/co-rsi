# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Portable operator checks: capabilities, Train projection, strict Gate."""

import unittest
from types import SimpleNamespace

from corsi.contracts.interfaces import DiagnoseContext
from corsi.contracts.models import ScopeView
from library.common.operators.diagnose.native_agent import NativeDiagnose


class WorkerTrainProjectionTests(unittest.TestCase):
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

    def test_diagnose_only_projects_train_execution_facts(self):
        model, calls = self.model()
        artifacts = []
        ctx = DiagnoseContext(
            call_id="one",
            config={},
            model=model,
            record=lambda name, value: artifacts.append(value),
        )
        report = dict(
            split="train",
            snapshot_id="parent",
            metrics=dict(correct=0),
            conditions=dict(private="DO_NOT_INCLUDE"),
            items=[
                dict(
                    task_id="train",
                    status="graded",
                    scores=dict(correct=0),
                    calls=[
                        dict(stage="execute", result=dict(output=dict(answer="train answer"))),
                        dict(stage="grade", result=dict(private="DO_NOT_INCLUDE")),
                    ],
                )
            ],
        )
        diagnosis = NativeDiagnose().diagnose(
            ScopeView("parent", {"prompts/system.md": b"system"}), report, ctx
        )
        self.assertEqual(diagnosis.parent_snapshot_id, "parent")
        self.assertIn("train answer", calls[0]["instruction"])
        self.assertNotIn("DO_NOT_INCLUDE", calls[0]["instruction"])
        self.assertEqual(len(artifacts), 1)

    def test_validation_feedback_is_rejected_before_model_call(self):
        model, calls = self.model()
        with self.assertRaises(ValueError):
            NativeDiagnose().diagnose(
                ScopeView("parent", {}),
                dict(split="val", snapshot_id="parent"),
                DiagnoseContext(call_id="one", config={}, model=model),
            )
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
