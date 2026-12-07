from __future__ import annotations


def test_jev_hook_live_guard_require_all_hooks_enabled_blocks_disabling() -> None:
    from corsi.contracts.models import ScopeView
    from library.algorithms.model_harness_rsi.operators.filter.jev_hook_live_guard import JevHookLiveGuard

    guard = JevHookLiveGuard(require_jev_gate=True, require_all_hooks_enabled=True)
    valid_gate_py = (
        b"async def before_tool(n, a, c): return None\n"
        b"async def after_tool(n, a, r, c): return None\n"
        b"async def before_final(ans, c): return None\n"
    )
    base_files = {
        "components.yaml": b"schema_version: 1\n",
        "agent.yaml": (
            b"prompts:\n  system: prompts/system.md\n"
            b"tools: [shell]\nrails: [jev_gate]\nskills: []\n"
        ),
        "prompts/system.md": b"system\n",
        "runtime/agent.py": b"def run(): pass\n",
        "middleware/jev_gate.py": valid_gate_py,
        "middleware/jev_gate_config.yaml": (
            b"enable_tool_gate: true\nenable_after_tool_gate: true\nmax_continues: 1\nconfidence_threshold: 0.6\n"
        ),
    }
    parent = ScopeView("p0", base_files)

    # Valid 3-hook config passes
    assert guard.check(parent, ScopeView("c0", dict(base_files)), (), {}, None).accepted is True

    # Disabling after_tool via config is rejected
    bad_at = dict(base_files)
    bad_at["middleware/jev_gate_config.yaml"] = (
        b"enable_tool_gate: true\nenable_after_tool_gate: false\nmax_continues: 1\n"
    )
    decision = guard.check(parent, ScopeView("c1", bad_at), (), {}, None)
    assert decision.accepted is False
    assert 'enable_after_tool_gate' in decision.reason

    # Disabling before_final via max_continues: 0 is rejected
    bad_bf = dict(base_files)
    bad_bf["middleware/jev_gate_config.yaml"] = (
        b"enable_tool_gate: true\nenable_after_tool_gate: true\nmax_continues: 0\n"
    )
    decision = guard.check(parent, ScopeView("c2", bad_bf), (), {}, None)
    assert decision.accepted is False
    assert 'max_continues' in decision.reason

    # Removing after_tool function from jev_gate.py is rejected
    bad_py = dict(base_files)
    bad_py["middleware/jev_gate.py"] = (
        b"async def before_tool(n, a, c): return None\n"
        b"async def before_final(ans, c): return None\n"
    )
    decision = guard.check(parent, ScopeView("c3", bad_py), (), {}, None)
    assert decision.accepted is False
    assert "disabled required JEV hook(s): ['after_tool']" in decision.reason

    # Reject each threshold independently to exercise both hooks.
    bad_thresh = dict(base_files)
    bad_thresh["middleware/jev_gate_config.yaml"] = (
        b"enable_tool_gate: true\nenable_after_tool_gate: true\nmax_continues: 1\n"
        b"confidence_threshold: 0.85\n"
    )
    decision = guard.check(parent, ScopeView("c4", bad_thresh), (), {}, None)
    assert decision.accepted is False
    assert 'confidence_threshold' in decision.reason

    bad_after_threshold = dict(base_files)
    bad_after_threshold["middleware/jev_gate_config.yaml"] += b"after_tool_threshold: 0.85\n"
    decision = guard.check(parent, ScopeView("c-after-threshold", bad_after_threshold), (), {}, None)
    assert decision.accepted is False
    assert "after_tool_threshold" in decision.reason

    # Stripping non-empty skills during M->H pruning is rejected
    with_skills = dict(base_files)
    with_skills["agent.yaml"] = (
        b"prompts:\n  system: prompts/system.md\n"
        b"tools: [shell]\nrails: [jev_gate]\nskills: [main]\n"
    )
    parent_with_skills = ScopeView("p_sk", with_skills)
    stripped_skills = dict(base_files)
    decision = guard.check(parent_with_skills, ScopeView("c5", stripped_skills), (), {}, None)
    assert decision.accepted is False
    assert "skills must not be stripped" in decision.reason

