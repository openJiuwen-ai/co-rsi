from __future__ import annotations

import json
from pathlib import Path

from corsi.adapters.targets.jev_model import JevBatchServingTarget
from corsi.contracts.model_rsi import ModelRef
from corsi.contracts.models import FileState
from corsi.substrate.evaluation.evaluator import Evaluator, Task
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot


def test_rule2_evaluator_bind_snapshot_loads_once_and_releases_vram_on_exit(tmp_path: Path):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    store = SnapshotStore(run_dir, FileRules(lambda _: True, "all"))
    seed_ref = ModelRef(
        model_id="jev-seed",
        base_model="Qwen/Qwen3.5-4B",
        format="portable_json_weights",
    )
    snap = store.save(
        build_snapshot(
            {
                "model/checkpoint_ref.json": FileState(seed_ref.to_bytes()),
                "recipe/inference_layout.yaml": FileState(b"temperature: 1.0\nlayout_mode: standard\n"),
            }
        )
    )
    target = JevBatchServingTarget(
        blob_store_dir=str(tmp_path / "blobs"),
        backend="portable_jev",
        runtime={"directory": str(run_dir)},
    )

    class SimpleJevGrader:
        grading_timeout = 5.0
        grader_id = "g1"
        runtime_id = "r1"
        metrics = {
            "hard_accuracy": dict(
                unit="fraction", direction="maximize", aggregation="mean", zero_is_failure=True
            )
        }
        failure_scores = None

        def grade(self, task, output, *, timeout):
            return dict(scores={"hard_accuracy": float(len(output["payload"]["probabilities"]) == 2)}, artifacts=[])

        def aggregate(self, scores):
            return {"hard_accuracy": sum(s["hard_accuracy"] for s in scores) / len(scores)}

    tasks = tuple(
        Task(f"t-{i}", f"c-{i}", "train", {"prompt": f"Question {i}", "candidates": ["Yes", "No"]})
        for i in range(5)
    )
    saved_facts = []
    from tests.support.benchmark import evaluation_prepared

    grader = SimpleJevGrader()
    evaluator = Evaluator(
        tasks, target, grader, saved_facts.append,
        prepared=evaluation_prepared(grader, tasks, no_model=True),
    )
    report = evaluator.evaluate(
        run_id="r-1",
        evaluation_id="eval-1",
        snapshot_id=snap.snapshot_id,
        split="train",
    )
    assert report["complete"] and report["valid"] == 5
    # Mounted ONCE across all 5 tasks and deterministically released on exit!
    assert [e["event"] for e in target.bind_events] == ["enter", "exit"]
    vram_state = json.loads((run_dir / "vram_session_state.json").read_text(encoding="utf-8"))
    assert vram_state["active"] is False

