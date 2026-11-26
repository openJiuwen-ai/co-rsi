# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Grade an existing operator project through the same Benchmark used by RSI."""

import argparse
import json
import time
from pathlib import Path

import yaml

from corsi.adapters.benchmarks.cannbench.benchmark import CannBenchOperators
from corsi.adapters.shared.project_bundle import digest, pack
from corsi.substrate.evaluation.evaluator import Task


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True, help="Benchmark config YAML")
    parser.add_argument("--project", type=Path, required=True, help="Source directory or tar.gz")
    parser.add_argument("--run-dir", type=Path, required=True, help="New evidence directory")
    args = parser.parse_args(argv)
    config = CannBenchOperators.normalize_config(
        yaml.safe_load(args.config.read_text(encoding="utf-8")),
        base_dir=args.config.resolve().parent,
    )
    prepared = CannBenchOperators.prepare(config, None)
    tasks = [Task(**record) for record in prepared["tasks"]]
    if len(tasks) != 1 or config["mode"] != "official":
        parser.error("Select exactly one operator in official mode")
    directory = args.run_dir.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    data = pack(args.project) if args.project.is_dir() else args.project.read_bytes()
    (directory / "project.tar.gz").write_bytes(data)
    (directory / "preparation.json").write_text(json.dumps(prepared, indent=2), encoding="utf-8")
    benchmark = CannBenchOperators.from_runtime(
        config,
        dict(directory=str(directory), run_id=directory.name, conditions=prepared["conditions"]),
    )
    task = tasks[0]
    output = dict(
        status="completed",
        output=dict(
            task_id=task.task_id,
            content_id=task.content_id,
            repetition=task.repetition,
            project=dict(path="project.tar.gz", sha256=digest(data)),
        ),
    )
    started = time.monotonic()
    result = benchmark.grade(task, output, timeout=benchmark.grading_timeout)
    result.update(task_id=task.task_id, elapsed_seconds=time.monotonic() - started)
    (directory / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
