from __future__ import annotations

import json


def test_model_recipe_optimizer_stratified_sampling_and_synthesis_fallback():
    from corsi.contracts.interfaces import OptimizeContext
    from library.algorithms.model_harness_rsi.operators.optimize.model_recipe_optimizer import (
        _compile_weighted_dataset,
        _synthesize_or_mine_hard_samples,
    )

    pool: list[dict] = []
    for i in range(500):
        pool.append(
            {
                "sample_id": f"t1-{i}",
                "tier": "tier1",
                "category": "general_choice",
                "prompt": f"T1 item {i}",
                "candidates": ["A", "B"],
                "gold_index": 0,
            }
        )
    for i in range(300):
        pool.append(
            {
                "sample_id": f"t2-{i}",
                "tier": "tier2",
                "category": "tool_selection",
                "prompt": f"T2 item {i}",
                "candidates": ["A", "B"],
                "gold_index": 1,
                "label_type": "soft" if i % 2 == 0 else "hard",
            }
        )
    for i in range(200):
        pool.append(
            {
                "sample_id": f"t3-{i}",
                "tier": "tier3",
                "category": "D2",
                "prompt": f"T3 item {i}",
                "candidates": ["A", "B"],
                "gold_index": 1,
            }
        )

    compiled = _compile_weighted_dataset(
        pool,
        {"general_choice": 0.5, "tool_selection": 2.0, "D2": 2.5},
        max_samples=100,
        seed_key="attempt-1:optimize",
    )
    assert len(compiled) == 100
    counts = {}
    for row in compiled:
        counts[row["category"]] = counts.get(row["category"], 0) + 1
    assert set(counts) == {"general_choice", "tool_selection", "D2"}
    assert counts["D2"] > counts["general_choice"]
    assert counts["tool_selection"] > counts["general_choice"]

    # Fallback hard-mining mode when ctx.model is None
    ctx_no_model = OptimizeContext(call_id="attempt-1:optimize")
    mined, stats = _synthesize_or_mine_hard_samples(
        pool_records=pool,
        synthesis_requests=[{"slice_key": "tool_selection", "never_solved_count": 3}],
        max_samples=8,
        ctx=ctx_no_model,
    )
    assert stats["mode"] == "reservoir_mining_fallback"
    assert len(mined) == 8
    assert all(m["category"] == "tool_selection" for m in mined)
    assert any(m.get("label_type") == "soft" for m in mined)

    # Live Worker synthesis mode when ctx.model is bound
    class _FakeModel:
        async def invoke(self, *, messages, **kwargs):
            return {
                "content": json.dumps(
                    [
                        {
                            "category": "D2",
                            "prompt": "Missing salary column in payroll table: ask or drop?",
                            "candidates": ["Ask clarification", "Drop silently"],
                            "gold_index": 0,
                        }
                    ]
                )
            }

    ctx_with_model = OptimizeContext(call_id="attempt-2:optimize", model=_FakeModel())
    synth, synth_stats = _synthesize_or_mine_hard_samples(
        pool_records=pool,
        synthesis_requests=[{"slice_key": "D2", "never_solved_count": 2}],
        max_samples=4,
        ctx=ctx_with_model,
    )
    assert synth_stats["mode"] == "worker_llm"
    assert len(synth) == 1
    assert synth[0]["category"] == "D2"
    assert synth[0]["source"] == "worker_llm_synthesis"

