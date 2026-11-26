# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""CANNBench scenario wiring: prepare, init, run and report without NPU or model."""

import json
import os
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    os.name != "posix", reason="Formal execution requires the POSIX process owner"
)

SPECS = {
    "desc.md": "# spec\n",
    "cases.yaml": "cases: []\n",
    "cases.csv": "shape\n",
    "golden.py": "def golden():\n    return 1\n",
}


def make_dataset(root):
    for level, names in ((1, ("exp", "swi_glu", "gcd")), (2, ("sort",))):
        for name in names:
            directory = root / "tasks" / f"level{level}" / name
            directory.mkdir(parents=True)
            (directory / "proto.yaml").write_text(
                f"operator:\n  name: {name.capitalize()}\n  category: math\n"
                f"  difficulty: L{level}\n",
                encoding="utf-8",
            )
            for file, content in SPECS.items():
                (directory / file).write_text(content, encoding="utf-8")
    return root


def test_stub_recipe_runs_every_stage_and_is_idempotent(tmp_path):
    from corsi.kernel.assembly import create_run, resume_run
    from examples.cannbench_operator.cannbench import build_recipe

    dataset = make_dataset(tmp_path / "data")
    recipe = build_recipe(
        dataset,
        Path("examples/cannbench_operator/seed"),
        mode="stub",
        levels=[1],
        train=0,
        gate=2,
        test=1,
        max_attempts=0,
    )
    with create_run(recipe, run_dir=tmp_path / "run") as run:
        result = run.run()
        assert result["reason"] == "attempt_limit"
        assert result["selected_version"] == run.root_id
        root_id = run.root_id
        directory = run.directory
    with resume_run(tmp_path / "run") as run:
        assert run.run() == result

    archive = (directory / "archive.jsonl").read_text(encoding="utf-8")
    records = [json.loads(line) for line in archive.splitlines() if line.strip()]
    evaluations = [
        record["event"] for record in records if record["event"]["kind"] == "evaluation_recorded"
    ]
    assert [event["evaluation_id"] for event in evaluations] == ["baseline"]
    gate = evaluations[0]
    assert gate["snapshot"]["snapshot_id"] == root_id
    assert gate["purpose"] == "val"
    assert gate["conditions"]["grader_id"].startswith("cannbench:")
    assert gate["conditions"]["split"] == "val"
    assert gate["conditions"]["task_ids"] == ["level1/exp", "level1/swi_glu"]
    assert set(gate["metrics"]) == {"correct", "score"}
    assert gate["metrics"]["correct"] == 1.0
    bundles = [path for path in (directory / "target-outputs").glob("*.tar.gz")]
    assert len(bundles) == 2


def test_official_mode_requires_an_evaluation_command(tmp_path):
    from examples.cannbench_operator.cannbench import build_recipe

    dataset = make_dataset(tmp_path / "data")
    with pytest.raises(ValueError):
        build_recipe(
            dataset,
            Path("examples/cannbench_operator/seed"),
            mode="stub",
            grading_mode="official",
        )
    recipe = build_recipe(
        dataset,
        Path("examples/cannbench_operator/seed"),
        mode="stub",
        grading_mode="official",
        levels=[1],
        train=0,
        gate=1,
        eval_command="bash scripts/run_evaluation.sh --source-dir {project} "
        "--task-dir {task_dir} --operator {operator} --device-id {device} "
        "--reports-dir {reports}",
        eval_cwd="/opt/cann-bench",
        eval_device="0",
    )
    config = recipe.config
    assert config["evaluation"]["benchmark"]["config"]["mode"] == "official"
    grading = config["evaluation"]["benchmark"]["config"]["eval"]
    assert grading["device"] == "0" and grading["cwd"] == "/opt/cann-bench"
    assert config["scope"]["editable"] == ["brief.md"]
    assert config["target"]["include"] == ["brief.md"]


def test_agent_mode_requires_the_outer_script_checkout(tmp_path):
    from examples.cannbench_operator.cannbench import build_recipe

    dataset = make_dataset(tmp_path / "data")
    with pytest.raises(ValueError):
        build_recipe(dataset, Path("examples/cannbench_operator/seed"), mode="agent")
