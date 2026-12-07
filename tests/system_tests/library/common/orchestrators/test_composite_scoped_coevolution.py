"""M1 acceptance tests for ScopedRuntime & multi-stage CompositeOrchestrator (`sequence` & `dag`)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import RecipeError, load_recipe, normalize_recipe
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore

HELPER_MOD = "tests.support.composite_coevolution"


def _seed_workspace(root: Path) -> Path:
    ws = root / "workspace_seed"
    (ws / "prompts").mkdir(parents=True, exist_ok=True)
    (ws / "middleware").mkdir(parents=True, exist_ok=True)
    (ws / "model").mkdir(parents=True, exist_ok=True)
    (ws / "runtime").mkdir(parents=True, exist_ok=True)
    (ws / "datasets").mkdir(parents=True, exist_ok=True)

    (ws / "prompts" / "system.md").write_text("Seed generic prompt.\n", encoding="utf-8")
    (ws / "prompts" / "extract.md").write_text("Seed extract prompt.\n", encoding="utf-8")
    (ws / "middleware" / "gate.yaml").write_text("threshold: 0.90\n", encoding="utf-8")
    (ws / "model" / "checkpoint_ref.json").write_text('{"level": 0}\n', encoding="utf-8")
    (ws / "runtime" / "locked.py").write_text("LOCKED = True\n", encoding="utf-8")
    (ws / "datasets" / "secret.txt").write_text("private answer\n", encoding="utf-8")
    return ws


def _base_recipe_dict(root: Path, composite_cfg: dict, *, max_attempts: int = 6) -> dict:
    _seed_workspace(root)
    return dict(
        schema_version=1,
        name="composite-scoped-m1-test",
        target=dict(
            source="./workspace_seed",
            include=[
                "prompts/**",
                "middleware/**",
                "model/checkpoint_ref.json",
                "runtime/**",
                "datasets/**",
            ],
            adapter=dict(module=HELPER_MOD, name="HybridLayerTarget", config={}),
        ),
        scope=dict(
            editable=[
                "prompts/**",
                "middleware/**",
                "model/checkpoint_ref.json",
            ],
            readonly=["runtime/**"],
            no_access=["datasets/**"],
        ),
        orchestrator=dict(
            use="composite",
            config=composite_cfg,
            operators=dict(
                select=dict(use="greedy_best"),
                rollout=dict(use="full_or_random_sampler"),
                diagnose=dict(module=HELPER_MOD, name="HarnessStageDiagnoser", config={}),
                optimize=dict(module=HELPER_MOD, name="HarnessStageOptimizer", config={}),
                filter=dict(module=HELPER_MOD, name="PassFilter", config={}),
                gate=dict(module=HELPER_MOD, name="ScoreOrEfficiencyGate", config={}),
            ),
        ),
        evaluation=dict(
            primary_metric="score",
            repetitions=1,
            execution_timeout=10,
            grading_timeout=10,
            benchmark=dict(module=HELPER_MOD, name="TwoLayerBenchmark", config={}),
        ),
        loop=dict(
            max_attempts=max_attempts,
            run_seed=42,
            stage_timeout=30,
            max_retries=0,
        ),
    )


def test_recipe_rejects_stage_scope_exceeding_root_scope_and_invalid_dag_rules(tmp_path: Path):
    # 1. Stage tries to make readonly `runtime/**` editable -> rejected at load_recipe (Invariant I-1)
    bad_scope_cfg = dict(
        mode="sequence",
        outer_rounds=1,
        stages=[
            dict(
                id="stage_illegal",
                scope=dict(editable=["prompts/**", "runtime/locked.py"]),
            )
        ],
    )
    recipe_path = tmp_path / "bad_scope.yaml"
    recipe_path.write_text(
        yaml.safe_dump(_base_recipe_dict(tmp_path, bad_scope_cfg), sort_keys=False),
        encoding="utf-8",
    )
    with pytest.raises(RecipeError, match="exceeds global root editable Scope"):
        load_recipe(recipe_path, validation_timeout=10)

    # 2. Invalid metric identifier in DAG `when` expression -> rejected at load_recipe
    bad_dag_cfg = dict(
        mode="dag",
        outer_rounds=1,
        stages=[
            dict(id="stage_h", scope=dict(editable=["prompts/**"])),
            dict(id="stage_m", scope=dict(editable=["model/checkpoint_ref.json"])),
        ],
        transitions=[
            {"from": "stage_h", "to": "stage_m", "when": "nonexistent_metric >= 2"},
        ],
    )
    dag_path = tmp_path / "bad_dag.yaml"
    dag_path.write_text(
        yaml.safe_dump(_base_recipe_dict(tmp_path, bad_dag_cfg), sort_keys=False),
        encoding="utf-8",
    )
    with pytest.raises(RecipeError, match="Unknown transition metric"):
        load_recipe(dag_path, validation_timeout=10)


def test_stage_scope_blocks_cross_layer_writes_at_runtime(tmp_path: Path):
    """Stage-H has `prompts/system.md` editable (narrowed from `prompts/**`); writing `model/checkpoint_ref.json` fails with ScopeViolation."""
    cfg = dict(
        mode="sequence",
        outer_rounds=1,
        stages=[
            dict(
                id="stage_harness",
                phase="harness",
                loop=dict(max_attempts=1),
                # Narrow `prompts/**` down to single file `prompts/system.md`!
                scope=dict(editable=["prompts/system.md"]),
                operators=dict(
                    optimize=dict(
                        module=HELPER_MOD,
                        name="HarnessStageOptimizer",
                        config=dict(behavior="illegal_model_write"),
                    )
                ),
            ),
            dict(
                id="stage_model",
                phase="model",
                loop=dict(max_attempts=1),
                scope=dict(editable=["model/checkpoint_ref.json"]),
                operators=dict(
                    diagnose=dict(module=HELPER_MOD, name="ModelStageDiagnoser", config={}),
                    optimize=dict(module=HELPER_MOD, name="ModelStageOptimizer", config={}),
                ),
            ),
        ],
    )
    recipe_path = tmp_path / "cross_write.yaml"
    recipe_path.write_text(
        yaml.safe_dump(_base_recipe_dict(tmp_path, cfg, max_attempts=4), sort_keys=False),
        encoding="utf-8",
    )
    resolved = load_recipe(recipe_path, validation_timeout=15)
    run_dir = tmp_path / "run_cross_write"

    with create_run(resolved, run_dir=run_dir) as prepared:
        result = prepared.run()
        # Stage-H failed with ScopeViolation (no illegal snapshot created!), then Stage-M still ran and promoted!
        attempts_by_id = {row["attempt_id"]: row["terminal"]["event"] for row in result["attempts"]}
        h_event = attempts_by_id["attempt-0-c0-stage_harness"]
        assert h_event["status"] == "failed"
        assert "model/checkpoint_ref.json" in h_event["reason"]

        m_event = attempts_by_id["attempt-1-c0-stage_model"]
        assert m_event["status"] == "promoted"
        assert len(result["versions"]) == 2


def test_composite_sequence_distinct_stage_operators_snapshot_handoff_and_frozen_idempotency(
    tmp_path: Path,
):
    cfg = dict(
        mode="sequence",
        outer_rounds=1,
        stages=[
            dict(
                id="stage_harness",
                phase="harness",
                loop=dict(max_attempts=1),
                scope=dict(editable=["prompts/**"]),
                operators=dict(
                    diagnose=dict(
                        module=HELPER_MOD, name="HarnessStageDiagnoser", config=dict(tag="h1")
                    ),
                    optimize=dict(
                        module=HELPER_MOD,
                        name="HarnessStageOptimizer",
                        config=dict(behavior="add_search"),
                    ),
                ),
            ),
            dict(
                id="stage_model",
                phase="model",
                loop=dict(max_attempts=1),
                scope=dict(editable=["model/checkpoint_ref.json"]),
                operators=dict(
                    diagnose=dict(module=HELPER_MOD, name="ModelStageDiagnoser", config={}),
                    optimize=dict(
                        module=HELPER_MOD,
                        name="ModelStageOptimizer",
                        config=dict(require_harness_handoff=True),
                    ),
                ),
            ),
            dict(
                id="stage_align",
                phase="harness",
                loop=dict(max_attempts=1),
                scope=dict(editable=["prompts/**"]),
                operators=dict(
                    optimize=dict(
                        module=HELPER_MOD,
                        name="HarnessStageOptimizer",
                        config=dict(behavior="align_prune"),
                    ),
                ),
            ),
        ],
    )
    recipe_path = tmp_path / "sequence_co_evo.yaml"
    recipe_path.write_text(
        yaml.safe_dump(_base_recipe_dict(tmp_path, cfg, max_attempts=5), sort_keys=False),
        encoding="utf-8",
    )
    resolved = load_recipe(recipe_path, validation_timeout=15)

    # Verify frozen=True round-trip idempotency for resume compatibility:
    refrozen = normalize_recipe(
        resolved.config,
        base_dir=resolved.base_dir,
        frozen=True,
    )
    assert refrozen.config == resolved.config
    assert refrozen.implementations == resolved.implementations

    run_dir = tmp_path / "run_sequence"
    with create_run(resolved, run_dir=run_dir) as prepared:
        result = prepared.run()
        assert result["status"] == "stopped"
        # Root + H1 + M1 + H_Align = 4 snapshots!
        assert len(result["versions"]) == 4
        final_id = result["selected_version"]
        test_report = prepared.audit(final_id)
        assert test_report["complete"] is True
        assert test_report["metrics"]["score"] == pytest.approx(1.0)
        assert test_report["metrics"]["tokens"] == pytest.approx(100.0)

    store = SnapshotStore(run_dir, FileRules(lambda _: True, "all"), create=False)
    final_snap = store.load(final_id)
    assert b"pruned_concise" in final_snap.files["prompts/system.md"].content
    model_json = json.loads(final_snap.files["model/checkpoint_ref.json"].content.decode("utf-8"))
    assert model_json == {"level": 1, "aligned_with_search": True}


def test_composite_dag_early_cuts_on_stall_and_resumes_idempotently(tmp_path: Path):
    call_log = tmp_path / "operator_calls.log"
    cfg = dict(
        mode="dag",
        outer_rounds=2,
        stages=[
            dict(
                id="stage_harness_stall",
                phase="harness",
                # Max 4 attempts, but early_stop_stall=2 cuts after 2 non-promoting attempts!
                loop=dict(max_attempts=4, early_stop_stall=2),
                scope=dict(editable=["prompts/**"]),
                operators=dict(
                    optimize=dict(
                        module=HELPER_MOD,
                        name="HarnessStageOptimizer",
                        config=dict(behavior="stall", log_file=str(call_log)),
                    )
                ),
            ),
            dict(
                id="stage_model",
                phase="model",
                loop=dict(max_attempts=1),
                scope=dict(editable=["model/checkpoint_ref.json"]),
                operators=dict(
                    diagnose=dict(module=HELPER_MOD, name="ModelStageDiagnoser", config={}),
                    optimize=dict(
                        module=HELPER_MOD,
                        name="ModelStageOptimizer",
                        config=dict(require_harness_handoff=False, log_file=str(call_log)),
                    ),
                ),
            ),
            dict(
                id="stage_harness_align",
                phase="harness",
                loop=dict(max_attempts=1),
                scope=dict(editable=["prompts/**"]),
                operators=dict(
                    optimize=dict(
                        module=HELPER_MOD,
                        name="HarnessStageOptimizer",
                        config=dict(behavior="align_prune", log_file=str(call_log)),
                    )
                ),
            ),
        ],
        transitions=[
            {
                "from": "stage_harness_stall",
                "to": "stage_model",
                "when": "stall_rounds >= 2 or jev_ece > 0.15",
            },
            {
                "from": "stage_model",
                "to": "stage_harness_align",
                "when": "model_promoted",
            },
            {
                "from": "stage_harness_align",
                "to": "__end__",
                "when": "stage_promoted_count >= 1",
            },
        ],
    )

    # First run capped at max_attempts=3 (2 stalled H attempts + 1 promoted M attempt, stopping right before H-align!)
    recipe_partial = tmp_path / "dag_partial.yaml"
    recipe_partial.write_text(
        yaml.safe_dump(_base_recipe_dict(tmp_path, cfg, max_attempts=3), sort_keys=False),
        encoding="utf-8",
    )
    resolved_3 = load_recipe(recipe_partial, validation_timeout=15)
    run_dir = tmp_path / "run_dag"

    with create_run(resolved_3, run_dir=run_dir) as prepared:
        res1 = prepared.run()
        # Only 2 stall attempts in stage_harness_stall (NOT 4!) + 1 promoted attempt in stage_model!
        assert len(res1["versions"]) == 2
        lines_after_part1 = call_log.read_text(encoding="utf-8").splitlines()
        assert len(lines_after_part1) == 3
        assert sum(1 for ln in lines_after_part1 if "harness_opt:stall" in ln) == 2
        assert sum(1 for ln in lines_after_part1 if "model_opt:" in ln) == 1

    # Verify resume_run with original recipe is a zero-work no-op for already committed steps:
    with resume_run(run_dir, recipe=resolved_3) as resumed:
        res2 = resumed.run()
        assert res2["selected_version"] == res1["selected_version"]
        assert len(call_log.read_text(encoding="utf-8").splitlines()) == 3

    # Also verify full DAG run to `__end__` reaches optimal 1.0 score & 100 tokens in 4 attempts (skipping 2 wasted H attempts + stopping at __end__ before outer_round 2!):
    recipe_full = tmp_path / "dag_full.yaml"
    recipe_full.write_text(
        yaml.safe_dump(_base_recipe_dict(tmp_path / "full_env", cfg, max_attempts=10), sort_keys=False),
        encoding="utf-8",
    )
    call_log.write_text("", encoding="utf-8")
    resolved_full = load_recipe(recipe_full, validation_timeout=15)
    run_full_dir = tmp_path / "run_dag_full"
    with create_run(resolved_full, run_dir=run_full_dir) as prepared_full:
        res_full = prepared_full.run()
        assert len(res_full["versions"]) == 3  # root + M1 + H_align
        lines_full = call_log.read_text(encoding="utf-8").splitlines()
        # 2 stall + 1 model + 1 align = 4 total calls (even though max_attempts=10 and outer_rounds=2!)
        assert len(lines_full) == 4
        audit_rep = prepared_full.audit(res_full["selected_version"])
        assert audit_rep["metrics"]["score"] == pytest.approx(1.0)
        assert audit_rep["metrics"]["tokens"] == pytest.approx(100.0)


def test_composite_agent_router_end_to_end_and_resume(tmp_path: Path) -> None:
    """Verify P2-B mode='agent_router' routes dynamically via AdaptiveStageRouter and resumes cleanly."""
    call_log = tmp_path / "router_calls.log"
    cfg = dict(
        mode="agent_router",
        outer_rounds=2,
        router=dict(cooldown_steps=1, hysteresis_margin=0.08, min_model_visits=1),
        stages=[
            dict(
                id="stage_harness_stall",
                phase="harness",
                loop=dict(max_attempts=1),
                scope=dict(editable=["prompts/**"]),
                operators=dict(
                    optimize=dict(
                        module=HELPER_MOD,
                        name="HarnessStageOptimizer",
                        config=dict(behavior="stall", log_file=str(call_log)),
                    )
                ),
            ),
            dict(
                id="stage_model",
                phase="model",
                loop=dict(max_attempts=1),
                scope=dict(editable=["model/checkpoint_ref.json"]),
                operators=dict(
                    diagnose=dict(module=HELPER_MOD, name="ModelStageDiagnoser", config={}),
                    optimize=dict(
                        module=HELPER_MOD,
                        name="ModelStageOptimizer",
                        config=dict(require_harness_handoff=False, log_file=str(call_log)),
                    ),
                ),
            ),
            dict(
                id="stage_harness_align",
                phase="harness",
                loop=dict(max_attempts=1),
                scope=dict(editable=["prompts/**"]),
                operators=dict(
                    optimize=dict(
                        module=HELPER_MOD,
                        name="HarnessStageOptimizer",
                        config=dict(behavior="align_prune", log_file=str(call_log)),
                    )
                ),
            ),
        ],
    )

    recipe_path = tmp_path / "agent_router.yaml"
    recipe_path.write_text(
        yaml.safe_dump(_base_recipe_dict(tmp_path, cfg, max_attempts=3), sort_keys=False),
        encoding="utf-8",
    )
    resolved = load_recipe(recipe_path, validation_timeout=15)
    run_dir = tmp_path / "run_router"

    with create_run(resolved, run_dir=run_dir) as prepared:
        res = prepared.run()
        assert len(res["versions"]) == 3  # root -> M1 -> H_align
        lines = call_log.read_text(encoding="utf-8").splitlines()
        assert len(lines) == 3
        assert "harness_opt:stall" in lines[0]
        assert "model_opt:" in lines[1]
        assert "harness_opt:align_prune" in lines[2]
        audit_rep = prepared.audit(res["selected_version"])
        assert audit_rep["metrics"]["score"] == pytest.approx(1.0)
        assert audit_rep["metrics"]["tokens"] == pytest.approx(100.0)

    with resume_run(run_dir, recipe=resolved) as resumed:
        res_re = resumed.run()
        assert res_re["selected_version"] == res["selected_version"]
        assert len(call_log.read_text(encoding="utf-8").splitlines()) == 3


def test_composite_same_stage_streak_does_not_collide_baseline(tmp_path: Path) -> None:
    """Consecutive self-loop steps on the same stage_id/cycle must not collide on baseline evaluation IDs."""
    call_log = tmp_path / "streak_calls.log"
    cfg = dict(
        mode="agent_router",
        outer_rounds=2,
        router=dict(cooldown_steps=1, hysteresis_margin=0.08, min_model_visits=0),
        stages=[
            dict(
                id="stage_harness",
                phase="harness",
                loop=dict(max_attempts=1),
                scope=dict(editable=["prompts/**"]),
                operators=dict(
                    optimize=dict(
                        module=HELPER_MOD,
                        name="HarnessStageOptimizer",
                        config=dict(behavior="align_prune", log_file=str(call_log)),
                    )
                ),
            ),
            dict(
                id="stage_model",
                phase="model",
                loop=dict(max_attempts=1),
                scope=dict(editable=["model/checkpoint_ref.json"]),
                operators=dict(
                    diagnose=dict(module=HELPER_MOD, name="ModelStageDiagnoser", config={}),
                    optimize=dict(
                        module=HELPER_MOD,
                        name="ModelStageOptimizer",
                        config=dict(require_harness_handoff=False, log_file=str(call_log)),
                    ),
                ),
            ),
        ],
    )

    recipe_path = tmp_path / "streak_router.yaml"
    recipe_path.write_text(
        yaml.safe_dump(_base_recipe_dict(tmp_path, cfg, max_attempts=4), sort_keys=False),
        encoding="utf-8",
    )
    resolved = load_recipe(recipe_path, validation_timeout=15)
    run_dir = tmp_path / "run_streak"

    with create_run(resolved, run_dir=run_dir) as prepared:
        res = prepared.run()
        assert res["status"] == "stopped"
        assert res["reason"] == "attempt_limit"
        lines = call_log.read_text(encoding="utf-8").splitlines()
        assert len(lines) == 4

    with resume_run(run_dir, recipe=resolved) as resumed:
        res_re = resumed.run()
        assert res_re["selected_version"] == res["selected_version"]
        assert len(call_log.read_text(encoding="utf-8").splitlines()) == 4


