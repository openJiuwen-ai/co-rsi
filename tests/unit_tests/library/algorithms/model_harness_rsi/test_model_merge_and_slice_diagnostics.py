from __future__ import annotations

from corsi.adapters.trainers import (
    linear_merge_tensors,
    ties_merge_tensors,
)
from library.algorithms.model_harness_rsi.operators._shared.model_data import compute_blind_slice_diagnostics


def test_refinement2_negative_alpha_merge_ties_and_blinded_overfit_warning():
    base = {"w": [1.0, 1.0, 1.0, 1.0]}
    good = {"w": [2.0, 1.0, 1.0, 1.0]}
    degraded = {"w": [1.0, 3.0, 1.0, 1.0]}
    # Subtract degraded branch direction (alpha = -0.5):
    merged_linear = linear_merge_tensors(base, [(good, 1.0), (degraded, -0.5)])
    assert merged_linear["w"] == [2.0, 0.0, 1.0, 1.0]

    branch_a = {"w": [1.8, 1.02, 1.0, 0.2]}
    branch_b = {"w": [1.6, 0.99, 2.2, 1.0]}
    merged_ties = ties_merge_tensors(base, [(branch_a, 0.5), (branch_b, 0.5)], density=0.5)
    assert merged_ties["w"][0] > 1.5 and merged_ties["w"][2] > 1.5

    prev_rollout = {
        "items": [
            {
                "task_id": f"p-{i}",
                "status": "graded",
                "scores": {"hard_accuracy": 1.0 if i < 8 else 0.0, "kl_loss": 0.90, "interface_valid": 1.0},
                "public_feedback": {"category": "permission_boundary"},
            }
            for i in range(10)
        ]
    }
    curr_rollout = {
        "items": [
            {
                "task_id": f"p-{i}",
                "status": "graded",
                "scores": {"hard_accuracy": 1.0 if i < 6 else 0.0, "kl_loss": 0.55, "interface_valid": 1.0},
                "public_feedback": {"category": "permission_boundary"},
            }
            for i in range(10)
        ]
    }
    diag_rows = compute_blind_slice_diagnostics(curr_rollout, previous_rollouts=[prev_rollout])
    assert len(diag_rows) == 1
    row = diag_rows[0]
    assert row.overfit_warning is True
    assert row.flipped_pass_to_fail == ("p-6", "p-7")
    assert row.never_solved_ids == ("p-8", "p-9")

