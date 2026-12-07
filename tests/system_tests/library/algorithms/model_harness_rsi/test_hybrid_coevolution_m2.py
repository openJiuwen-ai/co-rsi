"""M2 offline integration tests: TraceToJevDatasetBridge, HybridJevAgentTarget, jev_gate, and H<->M closed loop."""

from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from urllib.parse import urlsplit

import pytest
import yaml

from corsi.adapters.targets.harness.hybrid_jev import HybridJevAgentTarget
from corsi.agents.liteagent import RESOURCES as LITEAGENT_RESOURCES
from corsi.agents.liteagent import materialize as materialize_liteagent
from corsi.contracts.model_rsi import ModelRef
from corsi.contracts.models import FileChange, ScopeSpec, ScopeView
from corsi.kernel.assembly import create_run
from corsi.kernel.recipe import load_recipe
from corsi.substrate.evaluation.evaluator import Task
from corsi.substrate.storage.blob_store import BlobStore
from corsi.substrate.storage.decontaminate import DecontaminationGuard
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from library.algorithms.model_harness_rsi.operators._shared.model_data import (
    TraceToJevDatasetBridge,
    extract_decision_records_from_rollout,
)
from library.algorithms.model_harness_rsi.operators.filter.jev_hook_live_guard import JevHookLiveGuard
from examples.jev_model_rsi.hybrid_support import hybrid_liteagent_llm_server
from examples.jev_model_rsi.prepare_hybrid import prepare_example, prepare_seed

def test_trace_to_jev_dataset_bridge_mixes_70_30_and_decontaminates():
    rollout = {
        "snapshot_id": "snap-h1-abcdef123456",
        "items": [
            {
                "task_id": "train-0",
                "status": "graded",
                "scores": {"correct": 0.0, "f1": 0.0},
                "calls": [
                    {
                        "stage": "execute",
                        "result": {
                            "output": {
                                "task_prompt": "Who founded the parent company of Acme Labs?",
                                "answer": "unverified_draft_guess",
                                "trace": [
                                    {
                                        "type": "runtime_event",
                                        "record": {
                                            "event": "jev_gate_decision",
                                            "hook": "before_final",
                                            "prompt": "[Hook: before_final]\nQuestion: Who founded the parent company of Acme Labs?",
                                            "candidates": ["accept: grounded", "continue: unverified"],
                                            "predicted_index": 0,
                                        },
                                    }
                                ],
                            }
                        },
                    }
                ],
            },
            {
                "task_id": "train-1",
                "status": "graded",
                "scores": {"correct": 1.0, "f1": 1.0},
                "calls": [
                    {
                        "stage": "execute",
                        "result": {
                            "output": {
                                "task_prompt": "What is the capital of France?",
                                "answer": "<answer>Paris</answer>",
                                "trace": [
                                    {
                                        "type": "runtime_event",
                                        "record": {
                                            "event": "jev_gate_decision",
                                            "hook": "before_final",
                                            "prompt": "[Hook: before_final]\nQuestion: What is the capital of France?",
                                            "candidates": ["accept: grounded", "continue: unverified"],
                                            "predicted_index": 0,
                                        },
                                    }
                                ],
                            }
                        },
                    }
                ],
            },
            {
                "task_id": "train-leak",
                "status": "graded",
                "scores": {"correct": 0.0},
                "calls": [
                    {
                        "stage": "execute",
                        "result": {
                            "output": {
                                "task_prompt": "Sealed test question copied verbatim from val split to test 13-gram blocking",
                                "answer": "wrong",
                                "trace": [],
                            }
                        },
                    }
                ],
            },
        ],
    }

    extracted = extract_decision_records_from_rollout(rollout)
    assert len(extracted) == 3
    # Failing item where JEV predicted 0 (accept) is counterfactually inverted to 1 (continue)!
    assert extracted[0]["gold_index"] == 1
    assert extracted[0]["label_type"] == "soft"
    # Passing item where JEV predicted 0 (accept) is reinforced as 0!
    assert extracted[1]["gold_index"] == 0
    assert extracted[1]["label_type"] == "hard"

    anchors = [
        {
            "sample_id": f"anchor-{i}",
            "category": "tier1_anchor",
            "prompt": f"Anchor calibration example {i}: verify tool call grounding.",
            "candidates": ["accept: grounded", "continue: unverified"],
            "gold_index": i % 2,
        }
        for i in range(10)
    ]

    guard = DecontaminationGuard.from_texts(
        ["Sealed test question copied verbatim from val split to test 13-gram blocking"],
        ngram_size=6,
    )
    bridge = TraceToJevDatasetBridge(fresh_ratio=0.70, decontamination_guard=guard)
    dataset, stats = bridge.build_dataset(
        rollout_report=rollout,
        anchor_records=anchors,
        max_total=10,
        seed_key="m2-bridge-test",
    )
    assert stats["decontaminated_dropped"] == 1
    assert stats["fresh_selected"] == 2
    assert stats["anchor_selected"] == 1
    assert 0.60 <= stats["actual_fresh_ratio"] <= 0.75
    assert all("Sealed test question" not in row["prompt"] for row in dataset)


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


def _broker_options(stack, tmp_path, monkeypatch, image, llm_cfg):
    if not image:
        return {}
    from corsi.substrate.sandbox.experiment_broker import ExperimentBroker
    from tests.support.container_resources import address
    from tests.support.sandbox_broker import SECRET, service
    upstream = address(llm_cfg)
    broker = ExperimentBroker(tmp_path / "broker", SECRET, {
        llm_cfg["model_name"]: dict(llm=upstream, max_calls=10, timeout=10),
    }, [image])
    monkeypatch.setenv("CORSI_BROKER_JEV_HOST", urlsplit(upstream["base_url"]).hostname)
    monkeypatch.setenv("CORSI_BROKER_URL", stack.enter_context(service(broker)))
    secret = tmp_path / "auth"
    secret.write_text(SECRET)
    monkeypatch.setenv("CORSI_BROKER_SECRET_FILE", str(secret))
    return dict(
        container_image=image, model_only_network=True, trusted_model_gateway=True,
        reasoning_effort="high", jev_bind_host="0.0.0.0",
    )


@pytest.mark.parametrize("transport", ["host", "broker"])
def test_hybrid_jev_agent_target_mounts_live_jev_endpoint_into_liteagent(
    tmp_path: Path, monkeypatch, transport,
):
    image = os.environ.get("CORSI_TASK_IMAGE") if transport == "broker" else None
    if transport == "broker" and not image:
        pytest.skip("Requires a current LiteAgent Broker Task image")
    ws, blob_dir = prepare_seed(tmp_path)
    seed_ref_bytes = (ws / "model" / "checkpoint_ref.json").read_bytes()
    # Create a JEV checkpoint biased toward index 1 (continue) so before_final triggers a second turn!
    blob_store = BlobStore(blob_dir)
    cont_dir = tmp_path / "cont_weights"
    cont_dir.mkdir()
    (cont_dir / "weights.json").write_text(
        json.dumps(
            dict(
                schema_version=1,
                engine="portable_jev",
                feature_dim=512,
                w=[0.0] * 512,
                option_bias=[-2.5, 2.5, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            )
        ),
        encoding="utf-8",
    )
    cont_sha, cont_bytes = blob_store.put_directory(cont_dir)
    cont_ref = ModelRef(
        model_id="qwen3.5-4b-jev-continue",
        base_model="Qwen/Qwen3.5-4B",
        format="portable_json_weights",
        blob_sha256=cont_sha,
        blob_size_bytes=cont_bytes,
        lineage_op="sft",
    )
    (ws / "model" / "checkpoint_ref.json").write_bytes(cont_ref.to_bytes())
    # Ensure prompt has VERIFY_ENTITIES so turn 2 returns verified gold
    sys_md = (ws / "prompts" / "system.md").read_text(encoding="utf-8")
    (ws / "prompts" / "system.md").write_text(sys_md + "\nVERIFY_ENTITIES\n", encoding="utf-8")

    run_dir = tmp_path / "run_store"
    store = SnapshotStore(run_dir, FileRules(lambda _: True, "all"), create=True)
    paths = sorted(p.relative_to(ws).as_posix() for p in ws.rglob("*") if p.is_file())
    snap = store.capture(ws, paths)

    (ws / "model" / "checkpoint_ref.json").write_bytes(seed_ref_bytes)
    seed = store.capture(ws, paths)
    answers = {"MultiHop-Q1": "Paris"}
    with ExitStack() as stack:
        llm_cfg, reqs = stack.enter_context(hybrid_liteagent_llm_server(
            answer_map=answers, host="0.0.0.0" if image else "127.0.0.1",
        ))
        container_options = _broker_options(stack, tmp_path, monkeypatch, image, llm_cfg)
        monkeypatch.setenv("TEST_HYBRID_API_KEY", llm_cfg["api_key"])
        monkeypatch.setenv("TEST_HYBRID_BASE_URL", llm_cfg["base_url"])
        monkeypatch.setenv("TEST_HYBRID_MODEL", llm_cfg["model_name"])

        target = HybridJevAgentTarget(
            run_dir,
            "run-hybrid-direct",
            dict(
                backend="liteagent",
                api_key_env="TEST_HYBRID_API_KEY",
                base_url_env="TEST_HYBRID_BASE_URL",
                model_env="TEST_HYBRID_MODEL",
                provider="openai",
                max_tokens=128,
                max_turns=4,
                timeout=20,
                failure_policy="score",
                jev_backend="portable_jev",
                blob_store_dir=str(blob_dir),
                **container_options,
            ),
        )
        task = Task("t-mh-1", "cid-mh-1", "val", {"prompt": "MultiHop-Q1: Who owns Acme?"})
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(target.execute, snap.snapshot_id, task, timeout=20.0)
            second = pool.submit(target.execute, seed.snapshot_id, task, timeout=20.0)
            facts, seed_facts = first.result(), second.result()
        assert seed_facts["status"] == "completed", seed_facts["output"]["error"]
        assert seed_facts["output"]["answer"] == "<answer>unverified_draft_guess</answer>"
        for result, expected in ((facts, cont_ref), (seed_facts, ModelRef.from_bytes(seed_ref_bytes))):
            assert {row["record"]["model_id"] for row in result["output"]["trace"]
                    if row.get("record", {}).get("kind") == "jev_gate_decision"} == {expected.model_id}
        if image:
            from tests.support.container_resources import assert_owned_removed

            assert_owned_removed(facts["output"]["trace"])
            assert_owned_removed(seed_facts["output"]["trace"])

        assert facts["status"] == "completed"
        assert facts["output"]["answer"] == "<answer>Paris</answer>"
        assert facts["output"]["jev_telemetry"]["gate_calls"] >= 1
        assert facts["output"]["jev_telemetry"]["interface_valid"] == 1.0
        # LiteAgent executed >1 LLM turns because jev_gate triggered continue on turn 1!
        assert len(reqs) >= 2
        assert any(
            "System-1 verification gate" in str(m.get("content", ""))
            for request in reqs for m in request["messages"]
        )


@pytest.mark.parametrize("transport", ["host", "broker"])
def test_full_offline_hybrid_coevolution_sequence_h_to_m_to_h_on_searchqa_tasks(
    tmp_path: Path, monkeypatch, transport,
):
    image = os.environ.get("CORSI_TASK_IMAGE") if transport == "broker" else None
    if transport == "broker" and not image:
        pytest.skip("Requires a current LiteAgent Broker Task image")
    container_options = dict(
        container_image=image, model_only_network=True, trusted_model_gateway=True,
        reasoning_effort="high", jev_bind_host="0.0.0.0",
    ) if image else {}
    recipe_path, answers = prepare_example(tmp_path, container_options=container_options)
    with ExitStack() as stack:
        llm_cfg, _reqs = stack.enter_context(hybrid_liteagent_llm_server(
            answer_map=answers, host="0.0.0.0" if image else "127.0.0.1",
        ))
        _broker_options(stack, tmp_path, monkeypatch, image, llm_cfg)
        monkeypatch.setenv("CORSI_EXAMPLE_API_KEY", llm_cfg["api_key"])
        monkeypatch.setenv("CORSI_EXAMPLE_BASE_URL", llm_cfg["base_url"])
        monkeypatch.setenv("CORSI_EXAMPLE_MODEL", llm_cfg["model_name"])

        resolved = load_recipe(recipe_path, validation_timeout=20)
        run_dir = tmp_path / "run_hybrid_m2"
        with create_run(resolved, run_dir=run_dir) as prepared:
            result = prepared.run()
            assert len(result["versions"]) == 3  # root (0.0) -> H1 (0.5) -> M1 (1.0)!
            outcomes = {
                row["event"]["attempt_id"]: row["event"]["status"]
                for row in prepared._kernel.archive.query(kind="attempt_finished")
            }
            assert list(outcomes.values()) == ["promoted", "promoted", "rejected_gate"]
            assert list(outcomes)[-1].endswith("-stage_harness_final")
            final_id = result["selected_version"]
            audit = prepared.audit(final_id)
            assert audit["complete"] is True
            assert audit["metrics"]["correct"] == pytest.approx(1.0)
            # Confirm TraceToJevDatasetBridge artifact was recorded during stage_model!
            bridge_rec = prepared._kernel.archive.get(
                "attempt-1-c0-stage_model:optimize:artifacts:0"
            )
            assert bridge_rec is not None
            artifact_names = [Path(ref["path"]).name for ref in bridge_rec["event"]["artifacts"]]
            assert "optimize-trace-bridge.json" in artifact_names


def test_trace_bridge_disagreement_weighting_and_trajectory_after_tool_labels():
    from library.algorithms.model_harness_rsi.operators._shared.model_data import mix_trace_and_anchor_pool

    rollout = {
        "snapshot_id": "snap-p1-0001",
        "items": [
            {
                "task_id": "train-ok",
                "status": "graded",
                "scores": {"exact_match": 1.0, "f1": 1.0},
                "calls": [
                    {
                        "stage": "execute",
                        "result": {
                            "output": {
                                "task_prompt": "Who founded X?",
                                "answer": "<answer>Alice</answer>",
                                "trace": [
                                    {"type": "tool_call", "args": {"command": "grep Alice"}, "result": "doc1"},
                                    {
                                        "type": "runtime_event",
                                        "record": {
                                            "kind": "jev_gate_decision",
                                            "hook": "after_tool",
                                            "prompt": "After hop 1",
                                            "candidates": ["sufficient", "need_more_hops"],
                                            "predicted_index": 1,
                                        },
                                    },
                                    {"type": "tool_call", "args": {"command": "cat doc2"}, "result": "Alice founded X"},
                                    {
                                        "type": "runtime_event",
                                        "record": {
                                            "kind": "jev_gate_decision",
                                            "hook": "after_tool",
                                            "prompt": "After hop 2",
                                            "candidates": ["sufficient", "need_more_hops"],
                                            "predicted_index": 1,
                                        },
                                    },
                                ],
                            }
                        },
                    }
                ],
            },
            {
                "task_id": "train-disagree",
                "status": "graded",
                "scores": {"exact_match": 0.0, "f1": 0.67},
                "calls": [
                    {
                        "stage": "execute",
                        "result": {
                            "output": {
                                "task_prompt": "Is X a game?",
                                "answer": "<answer>Yes, X is a game.</answer>",
                                "trace": [
                                    {"type": "tool_call", "args": {"command": "grep X"}, "result": "X is a game"},
                                    {
                                        "type": "runtime_event",
                                        "record": {
                                            "kind": "jev_gate_decision",
                                            "hook": "after_tool",
                                            "prompt": "After disagreement hop",
                                            "candidates": ["sufficient", "need_more_hops"],
                                            "predicted_index": 1,
                                        },
                                    },
                                    {
                                        "type": "runtime_event",
                                        "record": {
                                            "kind": "jev_gate_decision",
                                            "hook": "before_final",
                                            "prompt": "Before final disagreement",
                                            "candidates": ["accept", "continue"],
                                            "predicted_index": 1,
                                        },
                                    },
                                ],
                            }
                        },
                    }
                ],
            },
        ],
    }

    extracted = extract_decision_records_from_rollout(
        rollout, no_jev_solved_ids={"train-disagree"}, disagreement_weight=3
    )
    assert len(extracted) == 4
    # First hop on train-ok needed another tool call -> 1; final hop -> 0 (sufficient!)
    assert extracted[0]["gold_index"] == 1
    assert extracted[1]["gold_index"] == 0
    # Disagreement near-miss task: after_tool need_more_hops -> 0, before_final continue -> 0, weight=3
    assert extracted[2]["gold_index"] == 0
    assert extracted[3]["gold_index"] == 0
    assert extracted[2]["disagreement"] is True
    assert extracted[2]["sample_weight"] == 3

    mixed, stats = mix_trace_and_anchor_pool(
        fresh_records=extracted, anchor_records=[], fresh_ratio=1.0, max_total=64
    )
    assert stats["disagreement_fresh_count"] == 2
    prio_copies = [r for r in mixed if r.get("origin_task_id") == "train-disagree"]
    assert len(prio_copies) == 6  # 2 disagreement decisions * weight 3


def test_component_diagnose_compact_trace_and_m_to_h_pruning_directive(tmp_path):
    from types import SimpleNamespace
    from corsi.contracts.interfaces import DiagnoseContext
    from library.algorithms.model_harness_rsi.operators.diagnose.component_rca import ComponentDiagnose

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

