# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Freeze and run one real six-direction group round in the managed CPU image."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import yaml


def freeze(platform, root):
    runtime = root / "runtime"
    runtime.mkdir(parents=True)
    for name in ("src", "library", "adapters", "config"):
        shutil.copytree(
            platform / name, runtime / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
        )
    (runtime / "examples").mkdir()
    if (platform / "examples/__init__.py").exists():
        shutil.copyfile(platform / "examples/__init__.py", runtime / "examples/__init__.py")
    shutil.copytree(
        platform / "examples/artifact_optimization",
        runtime / "examples/artifact_optimization",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    shutil.copyfile(platform / "pyproject.toml", runtime / "pyproject.toml")
    seed = root / "task"
    task = runtime / "examples/artifact_optimization/tasks/tetris_legacy_six"
    context = runtime / "adapters/benchmarks/games/tetris/context"
    shutil.copytree(task / "agents", seed / "agents")
    shutil.copytree(task / "context", seed / "context",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "reference", "league.py"))
    digest = hashlib.sha256()
    for folder, directory in (
        ("agents", seed / "agents"),
        ("context", context),
        ("context", seed / "context"),
    ):
        for path in sorted(directory.rglob("*")):
            if path.is_file():
                relative = Path(folder) / path.relative_to(directory)
                digest.update(relative.as_posix().encode() + b"\0" + path.read_bytes())
    fragment = yaml.safe_load((task / "operators.yaml").read_text())
    session = fragment["orchestrator"]["operators"]["optimize"]["config"]["session"]
    session.update(directory=str(root / "sessions"), input_fingerprint=digest.hexdigest())
    # Model credentials are process environment only; never include values in Recipe.
    fragment["orchestrator"]["operators"]["filter"] = dict(use="resource_guard")

    def ref(name):
        return dict(module="adapters.targets.games.tetris", name=name)

    recipe = dict(
        schema_version=1,
        name="tetris-six-directions-one-round",
        target=dict(
            source=str(seed),
            context=str(context),
            include=["agents/**", "context/**"],
            adapter=ref("Target"),
        ),
        scope=dict(editable=["agents/**"], readonly=["context/**"]),
        orchestrator=fragment["orchestrator"],
        loop=dict(
            max_attempts=1,
            stage_timeout=60,
            stage_overrides=dict(optimize=dict(timeout=1960)),
            max_retries=0,
            total_timeout=7200,
            concurrency=fragment["loop"]["concurrency"],
        ),
        evaluation=dict(
            benchmark=dict(use="tetris"),
            primary_metric="expectimax.rank",
            execution_timeout=180,
            grading_timeout=15,
            total_timeout=1500,
            recovery=dict(max_retries=0),
        ),
    )
    recipe_path = root / "recipe.yaml"
    recipe_path.write_text(yaml.safe_dump(recipe, sort_keys=False))
    return runtime, recipe_path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--platform", type=Path, default=Path("/platform"))
    parser.add_argument("--root", type=Path, default=Path("/work/experiment"))
    parser.add_argument("--export", type=Path, default=Path("/out"))
    args = parser.parse_args()
    from dotenv import dotenv_values

    values = dotenv_values("/model.env")
    model = values["MODEL_NAME"]
    os.environ.update(
        CORSI_MODEL_API_KEY=values["OPENAI_API_KEY"],
        CORSI_MODEL_BASE_URL=values["OPENAI_BASE_URL"],
        PYTHONUTF8="1",
    )
    runtime, recipe_path = freeze(args.platform, args.root)
    recipe = yaml.safe_load(recipe_path.read_text())
    recipe["orchestrator"]["operators"]["optimize"]["config"]["session"]["model"] = model
    recipe_path.write_text(yaml.safe_dump(recipe, sort_keys=False))
    os.environ["PYTHONPATH"] = str(runtime / "src") + ":" + str(runtime)
    args.export.mkdir(exist_ok=True, parents=True)
    plan = dict(
        model=model,
        rounds=1,
        agents=6,
        native_timeout_seconds=1800,
        max_tokens=None,
        max_turns=None,
        formal_matches_max=42,
        required_training=["distillation", "self-play"],
        recipe_sha256=hashlib.sha256(recipe_path.read_bytes()).hexdigest(),
        status="preflight",
    )
    (args.export / "plan.json").write_text(json.dumps(plan, indent=2))
    shutil.copyfile(recipe_path, args.export / "recipe.yaml")
    run_dir = args.root / "run"

    def command(*items):
        return subprocess.run(
            [sys.executable, "-m", "corsi", *items], cwd=runtime, env=dict(os.environ), check=True
        )

    try:
        command("doctor", "--recipe", str(recipe_path), "--components", "--format", "json")
        command("prepare", "--recipe", str(recipe_path), "--output", str(run_dir))
        plan["status"] = "running"
        (args.export / "plan.json").write_text(json.dumps(plan, indent=2))
        command("run", "--resume", "--output", str(run_dir))
        command("report", "--output", str(run_dir))
        plan["status"] = "completed"
    except BaseException as exc:
        plan.update(status="failed", reason=type(exc).__name__)
        raise
    finally:
        (args.export / "plan.json").write_text(json.dumps(plan, indent=2))
        # Native state and run remain on the named volume, including failed evidence.
        sys.stdout.write(f"EXPERIMENT_STATE {json.dumps(plan)}\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
