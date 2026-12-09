"""Verify compact trace evidence and pruning directives in component diagnosis."""

from __future__ import annotations

import json
from pathlib import Path

from corsi.contracts.interfaces import DiagnoseContext
from corsi.contracts.models import ScopeView
from library.algorithms.model_harness_rsi.operators.diagnose.component_rca import ComponentDiagnose


def test_component_diagnose_compact_trace_and_m_to_h_pruning_directive(tmp_path: Path) -> None:
    baseline_file = tmp_path / "no_jev_train_baseline.json"
    baseline_file.write_text(
        json.dumps({"solved_ids": ["t_disagree"]}), encoding="utf-8"
    )
    captured_messages = []

    class _FakeWorkerModel:
        async def invoke(self, *, messages):
            captured_messages.append(messages)
            payload = json.dumps(
                {
                    "summary": "Prune redundant after_tool hints and enforce exact <answer> tag.",
                    "findings": [
                        {
                            "observation": "t_disagree failed due to verbose answer and after_tool over-looping.",
                            "hypothesis": "Tighten prompts/system.md and middleware/jev_gate_config.yaml.",
                            "task_ids": ["t_disagree"],
                            "paths": ["prompts/system.md"],
                            "components": ["instructions"],
                            "insufficient_evidence": "",
                        }
                    ],
                }
            )
            return dict(
                output=payload,
                error=None,
                records=[dict(operation="ask")],
                agent_usage=dict(
                    complete=True, call_count=1, usage=dict(input_tokens=10, output_tokens=20)
                ),
            )

    op = ComponentDiagnose(
        policy={
            "strategy": "component_rca",
            "edit_budget": 10,
            "max_evidence_chars": 40000,
            "compact_trace_evidence": True,
            "no_jev_baseline_path": str(baseline_file),
            "modules": {"instructions": ["prompts/system.md"]},
            "editable_components": ["prompt"],
            "readonly_components": ["tool"],
        },
        declarations={"prompt": ["prompts/**"], "tool": ["tools/**"]},
    )
    parent = ScopeView("snap-parent", {"prompts/system.md": b"Be concise."})
    rollout = {
        "split": "train",
        "snapshot_id": "snap-parent",
        "items": [
            {
                "task_id": "t_disagree",
                "status": "graded",
                "scores": {"exact_match": 0.0, "f1": 0.67},
                "calls": [
                    {
                        "stage": "execute",
                        "result": {
                            "output": {
                                "task_prompt": "Test question",
                                "answer": "<answer>Sonic the Hedgehog</answer>",
                                "usage": {"llm_calls": 9, "total_tokens": 22000},
                                "trace": [
                                    {"type": "tool_call", "args": {"command": "grep Sonic"}, "result": "Sonic"},
                                    {
                                        "type": "runtime_event",
                                        "record": {
                                            "kind": "jev_gate_decision",
                                            "hook": "after_tool",
                                            "action": "need_more_hops",
                                            "confidence": 0.91,
                                        },
                                    },
                                ],
                            }
                        },
                    }
                ],
            }
        ],
    }
    artifacts = {}
    ctx = DiagnoseContext(
        call_id="att:diagnose",
        model=_FakeWorkerModel(),
        record=artifacts.__setitem__,
        inputs={"coevolution_handoff": {"m_to_h_pruning_active": True, "model_promoted_total": 1}},
    )
    report = op.diagnose(parent, rollout, ctx)
    assert len(report.findings) == 1
    sys_msg = captured_messages[0][0]["content"]
    user_msg = captured_messages[0][1]["content"]
    assert "Explicit M -> H Reverse Pruning Directive" in sys_msg
    assert "Disagreement-Aware Diagnosis Priority" in sys_msg
    assert "disagreement_vs_no_jev" in user_msg
    assert "t_disagree" in user_msg
    assert "trace_summary" in user_msg
