# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Compose stable fixture selections for tests that exercise flat Recipe wiring."""

from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

PROJECT = Path(__file__).resolve().parents[2]
ROOT = PROJECT / "tests/fixtures/experiment-composition"


def entry(
    benchmark="searchqa", method="component", mode="evolution", harness="miniagent", dataset="sampled"
):
    if benchmark in ("hotpotqa", "nq", "triviaqa", "musique"):
        dataset = "local"
    return dict(
        schema_version=2,
        name=f"{harness}-{benchmark}-{method}-{mode}",
        harness=str(
            PROJECT
            / "src/corsi/agents"
            / harness
            / ("miniagent-runtime.yaml" if harness == "miniagent" else "jiuwenswarm.yaml")
        ),
        dataset=str(ROOT / "datasets" / dataset / (benchmark + ".yaml")),
        method=str(ROOT / "methods" / (method + ".yaml")),
        mode=mode,
    )


def configuration(
    benchmark="searchqa",
    method="component",
    mode="evolution",
    harness="miniagent",
    dataset="sampled",
    overrides=None,
):
    from corsi.compatibility import experiment as canonical_experiment
    from corsi.run.experiment import _bind_evolution, _merge
    from corsi.run.experiment_composition import _limits, raw_composition

    with TemporaryDirectory(prefix="corsi-config-") as directory:
        path = Path(directory) / "entry.yaml"
        path.write_text(
            yaml.safe_dump(entry(benchmark, method, mode, harness, dataset)), encoding="utf-8"
        )
        value = raw_composition(path)["config"]
    patch = canonical_experiment(overrides or {})
    strategy = (patch.get("evolution") or {}).get("strategy")
    if strategy and strategy != (value.get("evolution") or {}).get("strategy"):
        value.pop("orchestrator", None)
    value = _merge(value, patch)
    _bind_evolution(value, {})
    _limits(value)
    return value


def write_config(
    path,
    *,
    benchmark="searchqa",
    method="component",
    mode="evolution",
    harness="miniagent",
    dataset="sampled",
    overrides=None,
    legacy=False,
):
    path = Path(path)
    value = configuration(benchmark, method, mode, harness, dataset, overrides)
    if legacy:
        path.write_text(yaml.safe_dump(value), encoding="utf-8")
    else:
        write_single_config(path, value)
    return path


def write_single_config(path, value):
    """Materialize an old fixture definition before exercising new-run entry points."""
    from tests.support.experiment_fixture_builder import portable_experiment
    from corsi.run.experiment import load_legacy_experiment

    path = Path(path)
    if value.get("schema_version") == 3:
        config = value
    else:
        legacy = load_legacy_experiment(path, content=yaml.safe_dump(value).encode())
        config = portable_experiment(legacy, path)
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    return config
