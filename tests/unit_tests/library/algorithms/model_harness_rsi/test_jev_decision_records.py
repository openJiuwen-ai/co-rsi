from __future__ import annotations

from library.algorithms.model_harness_rsi.operators._shared.model_data.trace_bridge import (
    extract_decision_records_from_rollout,
)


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



def test_trace_bridge_cost_aware_rewards_anti_cheat_and_counterfactual() -> None:
    rollout = {
        "snapshot_id": "snap-p2a",
        "items": [
            # Rescued by JEV (no-JEV failed, with-JEV passed) & cheaper than mean solved
            _make_rollout_item("t_rescue", em=1.0, tokens=800.0, pred_idx=1, probs=[0.45, 0.55]),
            # Solved by both, slower than mean solved
            _make_rollout_item("t_slow", em=1.0, tokens=2200.0, pred_idx=0, probs=[0.90, 0.10]),
            # Disagreement failure: no-JEV solved, JEV forced continue (pred_idx=1) and failed with tiny tokens
            _make_rollout_item("t_disagree", em=0.0, tokens=100.0, pred_idx=1, probs=[0.30, 0.70]),
            # Hard failure (neither solved), tiny tokens must NOT receive efficiency bonus
            _make_rollout_item("t_hard", em=0.0, tokens=50.0, pred_idx=0, probs=[0.85, 0.15]),
        ],
    }
    baseline_tasks = {
        "t_rescue": {"exact_match": 0.0, "f1": 0.0, "tokens": 1200},
        "t_slow": {"exact_match": 1.0, "f1": 1.0, "tokens": 1800},
        "t_disagree": {"exact_match": 1.0, "f1": 1.0, "tokens": 1000},
        "t_hard": {"exact_match": 0.0, "f1": 0.0, "tokens": 900},
    }
    records = extract_decision_records_from_rollout(
        rollout,
        no_jev_baseline_tasks=baseline_tasks,
        enable_cost_aware_rewards=True,
    )
    by_task = {r["origin_task_id"]: r for r in records}

    # Rescued + token-efficient -> reward > 1.25 on predicted action 1 and boundary_uncertain bumps weight
    r_rescue = by_task["t_rescue"]["candidate_rewards"]
    assert r_rescue[1] > 1.25
    assert r_rescue[0] == 0.0
    assert by_task["t_rescue"]["boundary_uncertain"] is True
    assert by_task["t_rescue"]["sample_weight"] == 2

    # Slow solved -> penalized relative to 1.0, yet positive
    r_slow = by_task["t_slow"]["candidate_rewards"]
    assert 0.5 <= r_slow[0] < 1.0

    # Disagreement failure -> negative penalty on wrong action pred_idx=1, NO efficiency bonus
    r_disagree = by_task["t_disagree"]["candidate_rewards"]
    assert r_disagree[0] == 1.0
    assert r_disagree[1] == -0.5

    # Hard failure with tiny tokens -> strict anti-cheating rule keeps gold_idx=1 reward=1.0, other=0.0
    r_hard = by_task["t_hard"]["candidate_rewards"]
    assert r_hard == [0.0, 1.0]

