"""L2 end-to-end closed-loop integration tests for Model-RSI & Composite H<->M orchestration."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from corsi.adapters.benchmarks.jevbench.harness_jev import HarnessAndDataJevBenchmark
from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import load_recipe
from corsi.substrate.storage.blob_store import BlobStore, ModelCatalog
from corsi.views.records import artifact
from examples.jev_model_rsi.prepare import prepare_example
from library.algorithms.model_harness_rsi.operators.diagnose.jev_slice_diagnoser import (
    JevSliceDiagnoser,
)


class PhaseRecordingDiagnoser(JevSliceDiagnoser):
    def diagnose(self, parent, rollout, ctx):
        ctx.record("scheduled-phase", {"phase": ctx.inputs["composite_phase"]})
        return super().diagnose(parent, rollout, ctx)


def test_l2_full_model_rsi_closed_loop_trains_decontaminates_merges_and_audits(tmp_path: Path):
    recipe_path = prepare_example(tmp_path)
    raw = yaml.safe_load(recipe_path.read_text(encoding="utf-8"))
    assert raw["evaluation"]["benchmark"]["use"] == "jev"
    resolved = load_recipe(recipe_path, validation_timeout=15)
    binding = resolved.config["evaluation"]["benchmark"]
    assert (binding["module"], binding["name"]) == (
        HarnessAndDataJevBenchmark.__module__,
        HarnessAndDataJevBenchmark.__name__,
    )
    run_dir = tmp_path / "run_out"

    with create_run(resolved, run_dir=run_dir) as prepared:
        result = prepared.run()
        assert result["status"] == "stopped"
        assert len(result["versions"]) >= 2
        selected = result["selected_version"]
        assert selected != prepared.root_id

        # Audit final promoted model on sealed Test split:
        test_report = prepared.audit(selected)
        assert test_report["complete"] is True
        assert test_report["metrics"]["hard_accuracy"] >= 0.90
        assert test_report["metrics"]["interface_valid"] == 1.0

    # Verify decontamination caught the planted 13-gram Test leak inside Optimize subprocess,
    # and Attempt-1 executed TIES weight-space merge once 2 promoted entries existed:
    trainer_receipts = [
        json.loads(p.read_text(encoding="utf-8"))
        for p in sorted(
            run_dir.glob("executions/*/artifacts/trainer-receipt-*.json"),
            key=lambda p: p.stat().st_mtime,
        )
    ]
    assert len(trainer_receipts) >= 2
    sft_receipts = [r for r in trainer_receipts if r["model_ref"]["lineage_op"] == "jev_ce_sft"]
    merge_receipts = [r for r in trainer_receipts if r["model_ref"]["lineage_op"] == "ties_merge"]
    assert len(sft_receipts) >= 1
    assert sft_receipts[0]["decontamination"]["removed_count"] >= 1
    assert "planted-test-leak-999" in sft_receipts[0]["decontamination"]["removed_sample_ids"]
    assert len(merge_receipts) >= 1
    assert len(merge_receipts[0]["model_ref"]["parent_model_ids"]) >= 2

    # Verify dual-track compute usage recorded in final summary:
    assert result["usage"]["training_steps"] > 0
    assert result["usage"]["training_gpu_seconds"] == 0

    # Verify VRAM session lock released cleanly:
    vram_state = json.loads((run_dir / "vram_session_state.json").read_text(encoding="utf-8"))
    assert vram_state["active"] is False

    # Verify ModelCatalog persisted lineage & promotion flags:
    catalog = ModelCatalog(run_dir / "model_catalog.json", blob_store=BlobStore(tmp_path / "shared_blobs"))
    promoted_entries = catalog.read_view().list_entries(promoted_only=True)
    assert len(promoted_entries) >= 2


def test_composite_orchestrator_alternates_harness_and_model_phases(tmp_path: Path):
    recipe_path = prepare_example(tmp_path)
    data = yaml.safe_load(recipe_path.read_text(encoding="utf-8"))
    data["orchestrator"]["use"] = "composite"
    data["orchestrator"]["config"] = {"phase_schedule": ["harness", "model"]}
    diagnose = data["orchestrator"]["operators"]["diagnose"]
    diagnose.pop("use")
    diagnose.update(
        module="tests.system_tests.library.algorithms.model_harness_rsi.test_model_rsi_closed_loop",
        name="PhaseRecordingDiagnoser",
    )
    data["loop"]["max_attempts"] = 2
    recipe_path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    resolved = load_recipe(recipe_path, validation_timeout=15)
    run_dir = tmp_path / "composite_run"
    with create_run(resolved, run_dir=run_dir) as prepared:
        assert prepared.orchestrator_use == "composite"
        result = prepared.run()
        assert result["status"] == "stopped"
        assert len(result["versions"]) >= 2
        phases = []
        for index in range(2):
            record = prepared._kernel.archive.get(f"attempt-{index}:diagnose:artifacts:0")
            ref = next(
                ref for ref in record["event"]["artifacts"]
                if Path(ref["path"]).name == "scheduled-phase.json"
            )
            phases.append(artifact(run_dir, ref)["phase"])
        assert phases == ["harness", "model"]


def test_resume_reuses_training_completed_before_candidate_commit(tmp_path: Path):
    recipe_path = prepare_example(tmp_path)
    data = yaml.safe_load(recipe_path.read_text())
    data["loop"]["max_attempts"] = 1
    recipe_path.write_text(yaml.safe_dump(data))
    run_dir = tmp_path / "interrupted"

    def interrupt(label):
        if label == "optimize:result":
            raise RuntimeError("interrupted after training")

    with create_run(load_recipe(recipe_path), run_dir=run_dir) as run:
        root = run.root_id
        run._kernel.checkpoint = interrupt
        with pytest.raises(RuntimeError, match="interrupted after training"):
            run.run()
        assert run._kernel.journal.get("attempt-0:optimize") is None

    receipts = {
        path: path.read_bytes()
        for path in run_dir.glob("executions/*/artifacts/trainer-receipt-*.json")
    }
    assert len(receipts) == 1
    with resume_run(run_dir) as run:
        result = run.run()
        assert result["selected_version"] != root
        receipt = json.loads(next(iter(receipts.values())))
        assert result["usage"]["training_steps"] == receipt["compute_usage"]["train_steps"]
    assert {
        path: path.read_bytes()
        for path in run_dir.glob("executions/*/artifacts/trainer-receipt-*.json")
    } == receipts
