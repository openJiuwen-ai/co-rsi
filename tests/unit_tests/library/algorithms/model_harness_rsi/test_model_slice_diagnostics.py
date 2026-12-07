from __future__ import annotations

from library.algorithms.model_harness_rsi.operators._shared.model_data import compute_blind_slice_diagnostics


def test_blind_slice_diagnostics_flags_lower_kl_with_hard_accuracy_regression():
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

