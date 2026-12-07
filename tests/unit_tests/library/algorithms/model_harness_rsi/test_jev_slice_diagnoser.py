from __future__ import annotations

import json
from pathlib import Path

from corsi.contracts.interfaces import DiagnoseContext
from corsi.contracts.model_rsi import ModelRef
from corsi.contracts.models import ScopeView
from library.algorithms.model_harness_rsi.operators.diagnose.jev_slice_diagnoser import JevSliceDiagnoser


def _make_rollout_item(
    task_id: str,
    *,
    em: float,
    tokens: float,
    pred_idx: int,
    probs: list[float] | None = None,
    hook: str = "before_final",
) -> dict:
    return {
        "task_id": task_id,
        "status": "graded",
        "scores": {"exact_match": em, "f1": em, "tokens": tokens},
        "calls": [
            {
                "stage": "execute",
                "result": {
                    "output": {
                        "task_prompt": f"Solve {task_id}",
                        "answer": "answer",
                        "tokens": tokens,
                        "trace": [
                            {
                                "type": "runtime_event",
                                "record": {
                                    "kind": "jev_gate_decision",
                                    "hook": hook,
                                    "predicted_index": pred_idx,
                                    "probs": probs or [0.5, 0.5],
                                    "candidates": [
                                        "accept: answer is verified",
                                        "continue: run another retrieval step",
                                    ],
                                    "prompt": f"Prompt for {task_id}",
                                },
                            }
                        ],
                    }
                },
            }
        ],
    }



def test_jev_slice_diagnoser_enables_cost_aware_rl_plan(tmp_path: Path) -> None:
    baseline_path = tmp_path / "no_jev_train_baseline.json"
    baseline_path.write_text(
        json.dumps({"tasks": {"t1": {"exact_match": 1.0, "f1": 1.0, "tokens": 900}}}),
        encoding="utf-8",
    )
    diagnoser = JevSliceDiagnoser(
        no_jev_baseline_path=str(baseline_path),
        enable_cost_aware_rewards=True,
    )
    rollout = {
        "snapshot_id": "snap-1",
        "items": [
            {
                **_make_rollout_item("t1", em=0.0, tokens=1100.0, pred_idx=1),
                "slices": {"category": "jev_before_final"},
            }
        ],
    }
    ctx = DiagnoseContext(call_id="diag-p2")
    parent = ScopeView(
        snapshot_id="snap-1",
        files={
            "model/checkpoint_ref.json": ModelRef(
                model_id="seed", base_model="portable-jev-seed", format="portable_json_weights"
            ).to_bytes()
        },
    )
    report = diagnoser.diagnose(parent, rollout, ctx)
    plan = json.loads(report.plan)
    assert plan["method"] == "jev_candidate_rl"
    assert plan["trace_bridge_count"] >= 1
    assert "candidate_rewards" in plan["trace_bridge_samples"][0]

