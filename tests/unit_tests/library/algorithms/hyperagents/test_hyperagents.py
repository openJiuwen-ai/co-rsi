# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Unit tests for HyperAgents (DGM-H) configuration, dynamic-midpoint selection and meta diagnosis."""

import json
import math
import random
from types import SimpleNamespace

import pytest

from corsi.contracts.models import OperatorContext, ScopeView, VersionSummary
from corsi.substrate.configuration import ConfigurationError
from library.algorithms.hyperagents.config import normalize_config, prepare, staged_task_subsets
from library.algorithms.hyperagents.operators import (
    HyperAgentsMetaDiagnose,
    HyperAgentsParentSelector,
    adjusted_score,
    child_penalty,
    choose_parent,
    parent_weights,
)

pytestmark = pytest.mark.unit


def test_config_validation_and_staged_splits():
    cfg = normalize_config({})
    assert cfg["parent_selection"] == "score_child_prop"
    assert cfg["parent_score_split"] == "val"
    assert cfg["child_penalty_mode"] == "exp_cubic"
    assert cfg["meta_agent_paths"] == ["prompts/meta_agent.md"]

    staged, extra, frac = staged_task_subsets(
        [f"t-{i}" for i in range(10)], normalize_config({"staged_eval_samples": 4})
    )
    assert staged == ("t-0", "t-1", "t-2", "t-3")
    assert extra == ("t-4", "t-5", "t-6", "t-7", "t-8", "t-9")
    assert math.isclose(frac, 0.4)

    full_only, no_extra, full_frac = staged_task_subsets(
        [f"t-{i}" for i in range(10)], normalize_config({"skip_staged_eval": True, "staged_eval_samples": 4})
    )
    assert len(full_only) == 10
    assert no_extra == ()
    assert full_frac == 1.0

    with pytest.raises(ConfigurationError):
        normalize_config({"parent_selection": "invalid"})
    with pytest.raises(ConfigurationError):
        normalize_config({"parent_score_split": "test"})
    with pytest.raises(ConfigurationError):
        normalize_config({"child_penalty_mode": "unknown"})
    with pytest.raises(ConfigurationError):
        normalize_config({"run_baseline": "unknown"})
    with pytest.raises(ConfigurationError):
        normalize_config({"meta_agent_paths": []})
    with pytest.raises(ValueError, match="Train and Validation"):
        prepare({}, tasks=[SimpleNamespace(split="train")])


def test_adjusted_score_and_child_penalty():
    assert adjusted_score({"score": 0.8, "run_full_eval": True, "staged_eval_frac": 0.2}) == pytest.approx(0.8)
    assert adjusted_score({"score": 0.8, "run_full_eval": False, "staged_eval_frac": 0.25}) == pytest.approx(0.2)
    assert adjusted_score(
        {"score": 0.2, "val_score": 0.9, "val_full_eval": True, "run_full_eval": False, "staged_eval_frac": 0.25},
        score_split="val",
    ) == pytest.approx(0.9)
    assert adjusted_score({"score": None, "run_full_eval": True}) is None

    assert child_penalty(0, mode="exp_cubic") == pytest.approx(1.0)
    assert child_penalty(8, mode="exp_cubic") == pytest.approx(math.exp(-1.0))
    assert child_penalty(3, mode="inverse") == pytest.approx(0.25)


def test_dynamic_midpoint_parent_selection_and_determinism():
    archive = [
        {"snapshot_id": "root", "score": 0.2, "children_count": 6, "valid_parent": True, "run_full_eval": True},
        {"snapshot_id": "v1", "score": 0.9, "children_count": 0, "valid_parent": True, "run_full_eval": True},
        {"snapshot_id": "v2", "score": 0.8, "children_count": 0, "valid_parent": False, "run_full_eval": True},
        {
            "snapshot_id": "v3",
            "score": 0.8,
            "children_count": 0,
            "valid_parent": True,
            "run_full_eval": False,
            "staged_eval_frac": 0.25,
        },
    ]
    assert choose_parent(archive, method="best") == "v1"
    assert choose_parent(archive, method="latest") == "v3"

    # Weights exclude invalid v2; v3 is adjusted to 0.2, so v1 has highest weight
    w = parent_weights(archive, "score_child_prop", top_k_midpoint=3, child_penalty_mode="exp_cubic")
    assert len(w) == 3
    assert w[1] > w[0]
    assert w[1] > w[2]

    # Deterministic sampling under same seed
    pick_a = [choose_parent(archive, method="score_child_prop", rng=random.Random(123)) for _ in range(5)]
    pick_b = [choose_parent(archive, method="score_child_prop", rng=random.Random(123)) for _ in range(5)]
    assert pick_a == pick_b

    # All invalid falls back to archive[0]
    all_invalid = [dict(node, valid_parent=False) for node in archive]
    assert choose_parent(all_invalid, method="best") == "root"


def test_parent_selector_operator():
    selector = HyperAgentsParentSelector(method="best", seed=7)
    versions = [
        VersionSummary(snapshot_id="root", val_score=0.2),
        VersionSummary(snapshot_id="v1", val_score=0.75),
    ]
    history = [SimpleNamespace(attempt="attempt-0", parent_id="root", candidate_id="v1", status="promoted")]
    ctx = OperatorContext(call_id="attempt-1", inputs={})
    selection = selector.select(versions, history, ctx)
    assert selection.parent_id == "v1"


def test_meta_diagnose_uses_evolved_meta_strategy_and_baselines():
    recorded = []
    prompts_seen = []

    def fake_ask(prompt):
        prompts_seen.append(prompt)
        return "```json\n" + json.dumps(
            dict(
                analysis="Analyzed archive trends.",
                task_agent_plan="Improve task reasoning.",
                meta_agent_plan="Add persistent failure memory to prompts/meta_agent.md.",
                implementation_plan="Update prompts/system.md and prompts/meta_agent.md.",
            )
        ) + "\n```"

    parent = ScopeView(
        snapshot_id="v1",
        files={
            "prompts/system.md": b"Solve task carefully.",
            "prompts/meta_agent.md": b"EVOLVED_META_STRATEGY_V1: track failure clusters.",
        },
    )
    rollout = {
        "items": [{"task_id": "t1", "status": "graded", "scores": {"score": 0.0}}],
        "inputs": {"t1": {"question": "2+2?"}},
    }

    # Full DGM-H mode reads evolved meta strategy from parent
    ctx = SimpleNamespace(
        inputs={
            "hyperagents": {
                "gen_id": 2,
                "iterations_left": 8,
                "run_baseline": None,
                "meta_agent_paths": ["prompts/meta_agent.md"],
                "archive_summary": [{"gen_id": "initial", "snapshot_id": "root", "train_score": 0.2}],
                "repo_path": "./",
            }
        },
        ask=fake_ask,
        model=None,
        record=lambda name, payload: recorded.append((name, payload)),
    )
    diagnoser = HyperAgentsMetaDiagnose()
    report = diagnoser.diagnose(parent, rollout, ctx)
    assert "EVOLVED_META_STRATEGY_V1" in prompts_seen[-1]
    assert "Remaining Evolution Iterations (`iterations_left`): 8" in prompts_seen[-1]
    assert "Meta Agent Plan" in report.plan

    # no_selfimprove mode fixes strategy to root and strips meta_agent_plan
    ctx_fixed = SimpleNamespace(
        inputs={
            "hyperagents": {
                "gen_id": 2,
                "iterations_left": 8,
                "run_baseline": "no_selfimprove",
                "meta_agent_paths": ["prompts/meta_agent.md"],
                "fixed_meta_files": {"prompts/meta_agent.md": "ROOT_INITIAL_META_ONLY"},
                "archive_summary": [],
                "repo_path": "./",
            }
        },
        ask=fake_ask,
        model=None,
        record=lambda name, payload: recorded.append((name, payload)),
    )
    report_fixed = diagnoser.diagnose(parent, rollout, ctx_fixed)
    assert "ROOT_INITIAL_META_ONLY" in prompts_seen[-1]
    assert "EVOLVED_META_STRATEGY_V1" not in prompts_seen[-1]
    assert "Meta Agent Plan" not in report_fixed.plan

    # reset_meta_agent=True on gen_id=1 ignores seeded meta file and falls back to initial instruction
    ctx_reset = SimpleNamespace(
        inputs={
            "hyperagents": {
                "gen_id": 1,
                "iterations_left": 9,
                "run_baseline": None,
                "meta_agent_paths": ["prompts/meta_agent.md"],
                "reset_meta_agent": True,
                "reset_task_agent": True,
                "archive_summary": [],
                "repo_path": "./",
            }
        },
        ask=fake_ask,
        model=None,
        record=lambda name, payload: recorded.append((name, payload)),
    )
    diagnoser.diagnose(parent, rollout, ctx_reset)
    assert "Modify any part of the codebase at `./`." in prompts_seen[-1]
    assert "reset_task_agent" in prompts_seen[-1]


def test_orchestrator_end_to_end_coevolution_baselines_and_resume():
    from library.algorithms.hyperagents.orchestrator import Orchestrator

    class FakeRuntime:
        def __init__(self, *, snapshots, task_scores, interrupt_after_gen=None):
            self.config = {"primary_metric": "score"}
            self.tasks = [
                SimpleNamespace(task_id=f"tr-{i}", split="train") for i in range(4)
            ] + [SimpleNamespace(task_id="va-0", split="val")]
            self.snapshots = dict(snapshots)
            self.task_scores = task_scores
            self.evals = {}
            self.records = {}
            self.rounds_state = {}
            self.attempts = {}
            self.calls = []
            self.interrupt_after_gen = interrupt_after_gen
            self.operators = SimpleNamespace(
                diagnose=self._diagnose_op,
                optimize=self._optimize_op,
                filter=self._filter_op,
            )

        def view(self, snapshot_id):
            return ScopeView(snapshot_id=snapshot_id, files=self.snapshots[snapshot_id])

        def evaluation_report(self, eval_id):
            return self.evals.get(eval_id)

        def evaluation_refs(self, reports):
            return [r["evaluation_id"] for r in reports]

        def evaluate(self, eval_id, snapshot_id, split, *, attempt=None, task_ids=None):
            if eval_id in self.evals:
                return self.evals[eval_id]
            ids = list(task_ids) if task_ids is not None else [t.task_id for t in self.tasks if t.split == split]
            score = self.task_scores(self.snapshots[snapshot_id], split)
            items = [
                dict(task_id=tid, status="graded", scores={"score": score}, calls=())
                for tid in ids
            ]
            report = dict(
                evaluation_id=eval_id,
                split=split,
                complete=True,
                metrics={"score": score},
                conditions={"metrics": {"score": {"direction": "maximize"}}},
                feedback={"items": items, "inputs": {}},
                items=items,
                inputs={},
            )
            self.evals[eval_id] = report
            return report

        def import_round(self, name):
            if name not in self.rounds_state:
                return 0, None
            gen, state = self.rounds_state[name]
            return gen + 1, state

        def rounds(self, name, start):
            yield from range(start, 100)

        def stop_reason(self):
            return None

        def load_record(self, key):
            return self.records.get(key)

        def record(self, key, value):
            self.records[key] = value
            return value

        def start(self, attempt, *, parent):
            self.attempts[attempt] = dict(parent=parent, status="started")

        def context(self, attempt):
            return OperatorContext(call_id=attempt, inputs={})

        def call(self, op, *, key, stage_input):
            if key in self.records:
                return self.records[key]
            self.calls.append(key)
            res = op(stage_input)
            self.records[key] = res
            return res

        def record_candidate(self, attempt, parent_id, mutation, parent_report):
            self.attempts[attempt]["candidate"] = mutation["snapshot_id"]

        def retain_update(self, attempt, parent_id, candidate, reason):
            self.attempts[attempt].update(status="promoted", candidate=candidate, reason=reason)

        def finish_attempt(self, attempt, status, reason, *, parent=None, candidate=None, evaluation_refs=None):
            self.attempts[attempt].update(status=status, reason=reason, candidate=candidate)

        def commit_round(self, name, gen, state, retained):
            self.rounds_state[name] = (gen, state)

        def checkpoint(self, label):
            if self.interrupt_after_gen is not None and label == "hyperagents:generation-committed":
                gen, _ = self.rounds_state["hyperagents"]
                if gen == self.interrupt_after_gen:
                    self.interrupt_after_gen = None
                    raise InterruptedError(label)

        def finish_selected(self, reason, retained, selected, *, selected_evaluation=None):
            return dict(
                reason=reason,
                retained=retained,
                selected_version=selected,
                selected_evaluation=selected_evaluation,
            )

        def _diagnose_op(self, stage_input):
            ha = stage_input["ctx"].inputs["hyperagents"]
            parent = self.view(stage_input["parent"])
            meta_text = parent.files.get("prompts/meta_agent.md", b"").decode()
            return SimpleNamespace(summary=f"meta={meta_text};left={ha['iterations_left']}", plan="plan")

        def _optimize_op(self, stage_input):
            attempt = stage_input["attempt"]
            parent_files = dict(self.snapshots[stage_input["parent"]])
            if attempt == "attempt-0":
                new_id = "snap-v1"
                parent_files["prompts/system.md"] = b"V1"
                parent_files["prompts/meta_agent.md"] = b"META_V1"
            else:
                new_id = "snap-v2"
                parent_files["prompts/system.md"] = b"V2"
                parent_files["prompts/meta_agent.md"] = b"META_V2"
            self.snapshots[new_id] = parent_files
            return dict(snapshot_id=new_id)

        def _filter_op(self, stage_input):
            return SimpleNamespace(accepted=True, reason="ok")

    def score_fn(files, split):
        text = files["prompts/system.md"].decode()
        return {"V2": 1.0, "V1": 0.6}.get(text, 0.2)

    # 1. Full DGM-H with staged eval + interrupt + resume reusing committed gen 0
    rt = FakeRuntime(
        snapshots={"root": {"prompts/system.md": b"INIT", "prompts/meta_agent.md": b"META_INIT"}},
        task_scores=score_fn,
        interrupt_after_gen=0,
    )
    cfg = normalize_config(
        {
            "max_generation": 2,
            "parent_selection": "best",
            "staged_eval_samples": 2,
            "staged_eval_threshold": 0.4,
            "staged_eval_strict_gt": True,
        }
    )
    ctx = SimpleNamespace(runtime=rt, config=cfg, root="root")
    with pytest.raises(InterruptedError):
        Orchestrator.run(ctx)
    calls_after_gen0 = list(rt.calls)
    assert calls_after_gen0 == ["attempt-0:diagnose", "attempt-0:optimize", "attempt-0:filter"]

    result = Orchestrator.run(ctx)
    assert result["selected_version"] == "snap-v2"
    # Gen 0 calls are reused on resume; only gen 1 calls are newly executed
    assert rt.calls == [
        "attempt-0:diagnose",
        "attempt-0:optimize",
        "attempt-0:filter",
        "attempt-1:diagnose",
        "attempt-1:optimize",
        "attempt-1:filter",
    ]
    # Gen 1 diagnose saw evolved META_V1 from snap-v1, and archive_summary never leaks val_score
    assert "meta=META_V1" in rt.records["attempt-1:diagnose"].summary
    # Staged eval: root (0.2 <= 0.4) skips full; snap-v1 (0.6 > 0.4) runs staged + full
    assert "hyperagents:init:train:full" not in rt.evals
    assert "attempt-0:train:full" in rt.evals
    assert "attempt-1:train:full" in rt.evals
    # parent_score_split="val" evaluates Val per generation and reuses it for final selection without extra Val calls
    assert "attempt-0:val" in rt.evals
    assert "attempt-1:val" in rt.evals
    assert result["selected_evaluation"] == "attempt-1:val"
    assert not any(k.startswith("hyperagents:val:") for k in rt.evals)

    # 2. no_selfimprove rejects candidates modifying meta_agent_paths
    rt_fixed = FakeRuntime(
        snapshots={"root": {"prompts/system.md": b"INIT", "prompts/meta_agent.md": b"META_INIT"}},
        task_scores=score_fn,
    )
    cfg_fixed = normalize_config({"max_generation": 1, "run_baseline": "no_selfimprove"})
    res_fixed = Orchestrator.run(SimpleNamespace(runtime=rt_fixed, config=cfg_fixed, root="root"))
    assert res_fixed["selected_version"] == "root"
    assert rt_fixed.attempts["attempt-0"]["status"] == "rejected_filter"
    assert "no_selfimprove" in rt_fixed.attempts["attempt-0"]["reason"]


def test_hyperagents_experiment_yaml_configures_via_native_methods():
    import yaml

    from corsi.run.native_methods import configure
    from tests.support.paths import PROJECT

    yaml_path = (
        PROJECT / "examples/searchqa_harness/variants/liteagent-sampled/liteagent-searchqa-hyperagents.yaml"
    )
    raw = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    ops = configure(raw)
    assert ops is not None
    assert raw["orchestrator"]["use"] == "hyperagents"
    assert raw["orchestrator"]["config"]["parent_selection"] == "score_child_prop"


def test_hyperagents_hook_config_validation():
    cfg = normalize_config(
        {
            "edit_select_parent": True,
            "select_parent_entrypoint": "./select_next_parent.py",
            "sandbox_hook_timeout": 5.0,
            "optimize_option": "both",
            "ensemble_entrypoint": "./ensemble.py",
            "ensemble_max_members": 4,
        }
    )
    assert cfg["edit_select_parent"] is True
    assert cfg["select_parent_entrypoint"] == "select_next_parent.py"
    assert cfg["optimize_option"] == "both"
    assert cfg["ensemble_entrypoint"] == "ensemble.py"
    assert cfg["ensemble_max_members"] == 4

    with pytest.raises(ConfigurationError, match="optimize_option"):
        normalize_config({"optimize_option": "invalid"})
    with pytest.raises(ConfigurationError, match="edit_select_parent"):
        normalize_config({"edit_select_parent": "yes"})
    with pytest.raises(ConfigurationError, match="sandbox_hook_timeout"):
        normalize_config({"sandbox_hook_timeout": 0})
    with pytest.raises(ConfigurationError, match="ensemble_max_members"):
        normalize_config({"ensemble_max_members": 0})


def test_hyperagents_select_parent_hook_fallback_and_budget_propagation():
    from corsi.substrate.metering.llm_meter import BudgetExhausted
    from library.algorithms.hyperagents.orchestrator import _select_parent_with_hook

    archive = [
        {"snapshot_id": "root", "parent_id": None, "gen_id": 0, "score": 0.5, "val_score": 0.5, "valid_parent": True}
    ]
    cfg = normalize_config({"edit_select_parent": True, "select_parent_entrypoint": "select_next_parent.py"})

    class RuntimeWithError:
        def __init__(self, exc):
            self.exc = exc

        def view(self, snap_id):
            return SimpleNamespace(files={"select_next_parent.py": b"def select_next_parent(p): return 'root'"})

        def run_sandbox_hook(self, *args, **kwargs):
            raise self.exc

    picked, fallback, reason = _select_parent_with_hook(
        RuntimeWithError(ValueError("invalid path")), archive, cfg, gen=0, selection_method="best", rng=random.Random(1)
    )
    assert picked == "root" and fallback is True and "ValueError" in reason

    with pytest.raises(BudgetExhausted):
        _select_parent_with_hook(
            RuntimeWithError(BudgetExhausted("limit")),
            archive,
            cfg,
            gen=0,
            selection_method="best",
            rng=random.Random(1),
        )

