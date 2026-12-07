from __future__ import annotations

import pytest

from corsi.adapters.trainers.verl_agent_rl import (
    prepare_prefix_faithful_rollout_groups,
)


def test_agent_lightning_rollout_level_grouping_and_loss_weights():
    # q1 has two rollouts: r1 split into 2 segments (total len 6), r2 has 1 segment (len 2).
    # Rollout-level baseline must average r1 and r2 equally: (1.0 + 0.0) / 2 = 0.5 (not (1+1+0)/3 = 0.667)!
    records = [
        dict(
            sample_id="r1-s0",
            task_id="q1",
            rollout_id="r1",
            session_id="r1",
            prompt_token_ids=[1, 2, 3],
            completion_token_ids=[10, 11],
            completion_logprobs=[-0.1, -0.2],
            prefix_continuity_valid=True,
            reward=1.0,
        ),
        dict(
            sample_id="r1-s1",
            task_id="q1",
            rollout_id="r1",
            session_id="r1",
            prompt_token_ids=[1, 2, 3, 10, 11, 4],
            completion_token_ids=[12, 13, 14, 15],
            completion_logprobs=[-0.1, -0.1, -0.2, -0.3],
            prefix_continuity_valid=True,
            reward=1.0,
        ),
        dict(
            sample_id="r2-s0",
            task_id="q1",
            rollout_id="r2",
            session_id="r2",
            prompt_token_ids=[1, 2, 3],
            completion_token_ids=[20, 21],
            completion_logprobs=[-0.4, -0.5],
            prefix_continuity_valid=True,
            reward=0.0,
        ),
    ]
    prepared = prepare_prefix_faithful_rollout_groups(records)
    assert len(prepared) == 3
    # Under the rollout-level baseline, both rewards are one standard deviation from the mean.
    assert prepared[0]["advantage"] == pytest.approx(1.0, rel=1e-5)
    assert prepared[0]["advantage"] == pytest.approx(-prepared[2]["advantage"], rel=1e-5)
    assert prepared[0]["advantage"] == pytest.approx(prepared[1]["advantage"], rel=1e-5)
    # Rollout-level token-mean weight sums to 1.0 across each rollout's segments:
    assert prepared[0]["per_token_loss_weight"] == pytest.approx(1.0 / 6.0)
    assert prepared[1]["per_token_loss_weight"] == pytest.approx(1.0 / 6.0)
    assert prepared[2]["per_token_loss_weight"] == pytest.approx(1.0 / 2.0)

