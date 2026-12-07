# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Portable operator checks: capabilities, Train projection, strict Gate."""

import unittest
from types import SimpleNamespace

from library.common.operators.gate.agent_gate import AgentGate


class AgentRetentionCostTests(unittest.TestCase):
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

    def test_gate_preserves_strict_gain_retention_and_token_cap(self):
        def report(first, second, tokens):
            return dict(
                split="val",
                complete=True,
                metrics=dict(correct=(first + second) / 2, tokens=tokens),
                items=[
                    dict(task_id=str(index), repetition=0, scores=dict(correct=score))
                    for index, score in enumerate((first, second))
                ],
            )

        gate = AgentGate()
        self.assertFalse(gate.decide(report(1, 1, 10), report(1, 1, 10), None).accepted)
        self.assertTrue(gate.decide(report(1, 1, 20), report(1, 0, 10), None).accepted)
        self.assertFalse(gate.decide(report(1, 1, 21), report(1, 0, 10), None).accepted)
        self.assertFalse(gate.decide(report(0, 1, 10), report(1, 0, 10), None).accepted)

    def test_gate_rejects_skipped_tasks_and_missing_usage(self):
        parent = dict(
            split="val",
            complete=True,
            metrics=dict(correct=0.5, tokens=10),
            items=[dict(task_id="one", repetition=0, status="graded", scores=dict(correct=1))],
        )
        child = dict(
            split="val",
            complete=True,
            metrics=dict(correct=1, tokens=1),
            items=[dict(task_id="one", repetition=0, status="error", scores=dict(correct=0))],
        )
        self.assertFalse(AgentGate().decide(child, parent, None).accepted)
        child["items"][0].update(status="graded", scores=dict(correct=1))
        child["usage_complete"] = False
        self.assertFalse(AgentGate().decide(child, parent, None).accepted)

    def test_gate_m_to_h_pareto_tie_promotion_requires_handoff_retention_and_token_cut(self):
        from corsi.views.reading import decision_reason
        from library.algorithms.model_harness_rsi.operators.gate.agent_gate import AgentGate

        def report(first, second, tokens):
            return dict(
                split="val",
                complete=True,
                metrics=dict(correct=(first + second) / 2, tokens=tokens),
                items=[
                    dict(task_id=str(index), repetition=0, status="graded", scores=dict(correct=score))
                    for index, score in enumerate((first, second))
                ],
            )

        gate = AgentGate(
            require_strict_improvement=True,
            minimum_retention=0.95,
            maximum_token_ratio=1.5,
            pareto_tie_token_ratio=0.85,
            pareto_tie_minimum_retention=1.0,
            pareto_tie_only_after_model_promotion=True,
        )
        parent = report(1, 0, 1000)

        # 1. Tie with >=15% token reduction but NO m_to_h_pruning_active handoff -> rejected.
        d_no_handoff = gate.decide(report(1, 0, 800), parent, SimpleNamespace(inputs={}))
        self.assertFalse(d_no_handoff.accepted)

        # 2. Active M->H handoff, tie, retention=1.0, but token_ratio=0.90 > 0.85 -> rejected.
        active_ctx = SimpleNamespace(inputs={"coevolution_handoff": {"m_to_h_pruning_active": True}})
        d_too_expensive = gate.decide(report(1, 0, 900), parent, active_ctx)
        self.assertFalse(d_too_expensive.accepted)

        # 3. Active M->H handoff, tie, token_ratio=0.80 <= 0.85, but solved task regressed (retention=0.0) -> rejected.
        d_regressed = gate.decide(report(0, 1, 800), parent, active_ctx)
        self.assertFalse(d_regressed.accepted)

        # 4. Active M->H handoff, tie, retention=1.0, token_ratio=0.80 <= 0.85 -> accepted!
        d_pareto = gate.decide(report(1, 0, 800), parent, active_ctx)
        self.assertTrue(d_pareto.accepted)
        self.assertIn("mode=m_to_h_pareto_tie", d_pareto.reason)
        self.assertEqual(decision_reason(d_pareto.reason), "满足候选验收条件")


if __name__ == "__main__":
    unittest.main()
