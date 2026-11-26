# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Synthetic data and local native Target for offline evolution lifecycle tests.

Only the dataset and Task container transport are substituted. Production policy,
Worker processes, scoring, candidate checks, selection and journals stay real.
"""

import hashlib
import json
from pathlib import Path

from corsi.adapters.benchmarks.registry import Benchmark
from corsi.adapters.shared.native_options import native_llm, native_options
from corsi.adapters.targets.harness.legacy import SnapshotHarness
from corsi.agents.registry import harness, resolve


def install_synthetic_benchmark(monkeypatch):
    """Use synthetic preparation and declare its actual generated inputs."""
    from corsi.adapters.benchmarks.registry import BENCHMARKS
    from corsi.run import experiment

    monkeypatch.setitem(BENCHMARKS, "searchqa", SyntheticBenchmark(**vars(BENCHMARKS["searchqa"])))
    original = experiment.plan_experiment

    def planned(*args, **kwargs):
        plan = original(*args, **kwargs)
        if plan["resolved"]["config"]["benchmark"]["name"] == "searchqa":
            # SyntheticBenchmark.prepare generates JSONL directly, without a raw cache.
            plan["data_plan"] = dict(benchmark="synthetic", files={})
            plan["generated_resources"] = [plan["generated_resources"][0]] + [
                dict(
                    field=f"evaluation.benchmark.config.{split}",
                    path=str(Path(plan["base_dir"]) / "dataset" / f"{split}.jsonl"),
                    kind="file",
                )
                for split in ("train", "val", "test")
            ]
        return plan

    monkeypatch.setattr(experiment, "plan_experiment", planned)


class LocalTarget(SnapshotHarness):
    def _model_config(self):
        # Host processes use the local provider, rather than Docker's model-egress.
        return native_llm(dict(self.config, container_image=None))

    def _adapter(self, llm, timeout):
        options = native_options(self.config)
        for key in (
            "container_image",
            "model_only_network",
            "trusted_model_gateway",
            "upstream_stream",
            "max_calls",
        ):
            options.pop(key, None)
        return resolve(harness("miniagent").task)(llm, **options)


class SyntheticBenchmark(Benchmark):
    def prepare(self, destination, cache, options, *, offline, cancelled):
        root = Path(destination)
        root.mkdir()
        checksums = {}
        for split in ("train", "val", "test"):
            rows = [
                dict(
                    task_id=f"{split}-{i}",
                    group=f"{split}-family-{i}",
                    prompt=f"{split.upper()}_QUESTION_{i}: Reply with the required exact format.",
                    expected="42",
                    grading="exact",
                )
                for i in range(options["counts"][split])
            ]
            path = root / f"{split}.jsonl"
            path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
            checksums[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        (root / "manifest.json").write_text(json.dumps(dict(sha256=checksums)), encoding="utf-8")

    def adapter(self, options):
        return dict(
            module="corsi.adapters.benchmarks.reference_answer",
            name="ReferenceAnswerBenchmark",
            config={split: f"dataset/{split}.jsonl" for split in ("train", "val", "test")},
        )


def synthetic_source_plan(monkeypatch):
    """Declare synthetic generated splits to the real preflight checks."""
    from corsi.run import experiment

    original = experiment.plan_experiment

    def planned(*args, **kwargs):
        plan = original(*args, **kwargs)
        plan["data_plan"] = dict(benchmark="synthetic", cache_key="synthetic", files={})
        plan["generated_resources"] += [
            dict(
                field="evaluation.benchmark.config." + split,
                path=str(Path(plan["base_dir"]) / "dataset" / (split + ".jsonl")),
                kind="file",
            )
            for split in ("train", "val", "test")
        ]
        return plan

    monkeypatch.setattr(experiment, "plan_experiment", planned)
    for key, value in [
        ("OPENAI_API_KEY", "offline-fixture"),
        ("OPENAI_BASE_URL", "https://example.invalid/v1"),
        ("MODEL_NAME", "offline"),
        ("WORKER_MODEL_NAME", "offline"),
    ]:
        monkeypatch.setenv(key, value)
