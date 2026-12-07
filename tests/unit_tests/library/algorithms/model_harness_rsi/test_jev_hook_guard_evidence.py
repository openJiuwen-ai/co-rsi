from __future__ import annotations

from pathlib import Path

import yaml

from corsi.agents.liteagent import RESOURCES as LITEAGENT_RESOURCES
from corsi.agents.liteagent import materialize as materialize_liteagent
from corsi.contracts.models import FileChange, ScopeView
from library.algorithms.model_harness_rsi.operators.filter.jev_hook_live_guard import JevHookLiveGuard


def test_jev_hook_live_guard_blocks_broken_middleware_and_bad_telemetry(tmp_path: Path):
    ws = tmp_path / "ws"
    materialize_liteagent(ws, LITEAGENT_RESOURCES)
    agent_cfg = yaml.safe_load((ws / "agent.yaml").read_text(encoding="utf-8"))
    agent_cfg["rails"] = ["jev_gate"]
    (ws / "agent.yaml").write_text(yaml.safe_dump(agent_cfg, sort_keys=False), encoding="utf-8")

    files = {}
    for p in ws.rglob("*"):
        if p.is_file():
            files[p.relative_to(ws).as_posix()] = p.read_bytes()

    parent = ScopeView(snapshot_id="parent-1", files=files)
    guard = JevHookLiveGuard(require_jev_gate=True, max_interface_mismatch_rate=0.0)

    # 1. Valid candidate passes
    assert guard.check(parent, parent, (), {"items": []}, None).accepted is True

    # 2. Broken syntax in middleware/jev_gate.py is rejected
    bad_syntax_files = dict(files)
    bad_syntax_files["middleware/jev_gate.py"] = b"async def before_final(:\n    pass\n"
    bad_view = ScopeView(snapshot_id="cand-bad-syntax", files=bad_syntax_files)
    res_syntax = guard.check(parent, bad_view, (FileChange("middleware/jev_gate.py", "modified"),), {}, None)
    assert res_syntax.accepted is False
    assert "Invalid syntax" in res_syntax.reason

    # 3. Missing jev_gate in agent.yaml is rejected
    no_mw_files = dict(files)
    no_mw_cfg = dict(agent_cfg, rails=[])
    no_mw_files["agent.yaml"] = yaml.safe_dump(no_mw_cfg, sort_keys=False).encode("utf-8")
    res_mw = guard.check(parent, ScopeView("cand-no-mw", no_mw_files), (), {}, None)
    assert res_mw.accepted is False
    assert "jev_gate" in res_mw.reason

    # 4. Rollout TIMR telemetry > 0 is rejected
    bad_rollout = {
        "items": [
            {
                "calls": [
                    {
                        "stage": "execute",
                        "result": {
                            "output": {
                                "jev_telemetry": {
                                    "gate_calls": 1,
                                    "fallback_errors": 1,
                                    "mean_latency_ms": 4.0,
                                    "interface_valid": 0.0,
                                }
                            }
                        },
                    }
                ]
            }
        ]
    }
    res_timr = guard.check(parent, parent, (), bad_rollout, None)
    assert res_timr.accepted is False
    assert "TIMR" in res_timr.reason
