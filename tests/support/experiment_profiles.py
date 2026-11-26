# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Explicit neutral Prompt-only profiles for legacy protocol regression tests.

Public paired configurations are exercised independently by test_benchmark_pairs.
These fixtures keep old synthetic datasets and fake Archive reports independent
of the public experiment defaults.
"""

from pathlib import Path


def legacy_experiment(name):
    filename = "searchqa-smoke" if name == "searchqa" else name
    return Path(__file__).parents[1] / "fixtures/legacy-config" / (filename + ".yaml")


def write_experiment_profile(path, name):
    """Retain legacy fixture values in a single-file input for current entry points."""
    filename = "searchqa-smoke" if name == "searchqa" else name
    fixture = Path(__file__).parents[1] / "fixtures/experiment-profiles" / (filename + ".yaml")
    path.write_bytes(fixture.read_bytes())
    return path


def fixture_source_plan(monkeypatch, definition, raw):
    """Expose the same synthetic source manifest to preflight and preparation."""
    from corsi.run import experiment

    original = experiment.plan_experiment

    def planned(*args, **kwargs):
        plan = original(*args, **kwargs)
        plan["data_plan"] = dict(definition, cache_key=raw.name)
        return plan

    monkeypatch.setattr(experiment, "plan_experiment", planned)
    for key, value in [
        ("OPENAI_API_KEY", "offline-fixture"),
        ("OPENAI_BASE_URL", "https://example.invalid/v1"),
        ("MODEL_NAME", "offline"),
        ("WORKER_MODEL_NAME", "offline"),
    ]:
        monkeypatch.setenv(key, value)
