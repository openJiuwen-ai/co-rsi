# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared test components for pair archive."""

import pytest

from corsi.run.experiment_run import execute
from tests.support.experiment_configs import write_config
from tests.support.resource_evolution import install_synthetic_benchmark


@pytest.fixture
def pair(tmp_path, monkeypatch, local_component_checks):
    install_synthetic_benchmark(monkeypatch)
    for key, value in dict(
        OPENAI_API_KEY="offline-fixture",
        MODEL_NAME="offline",
        WORKER_MODEL_NAME="offline",
        OPENAI_BASE_URL="https://example.invalid/v1",
    ).items():
        monkeypatch.setenv(key, value)
    paths = []
    for case, attempts in (("baseline", 0), ("candidate", None)):
        config = tmp_path / f"{case}.yaml"
        write_config(config, mode="baseline" if attempts == 0 else "evolution", dataset="sampled")
        root = tmp_path / case
        execute(root, config=config, prepare_only=True, offline=True)
        paths.append(root)
    return paths
