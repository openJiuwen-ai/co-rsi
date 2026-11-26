# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Select execution backends without importing optional Agent frameworks.

This factory selects adapters only; it does not implement the shared Runner.
JiuwenSwarm options include source_dir and python_executable for its own venv.
"""

from corsi.agents import DEFAULT_AGENT
from corsi.agents.registry import harness, resolve


def create_target(llm_config, backend=None, **options):
    backend = backend or DEFAULT_AGENT
    return resolve(harness(backend).task)(llm_config, **options)


def create_worker(llm_config, backend=None, **options):
    backend = backend or DEFAULT_AGENT
    worker = harness(backend).worker
    execution = options.pop("worker_execution", None)
    if backend == "jiuwenswarm":
        from corsi.adapters.shared.worker_options import jiuwen_worker_execution

        if jiuwen_worker_execution(execution) == "process":
            worker = "corsi.adapters.workers.jiuwenswarm:JiuwenSwarmWorker"
    elif execution is not None:
        raise ValueError("worker_execution is only supported by JiuwenSwarm")
    if worker is None:
        raise ValueError(f"Harness {backend} does not provide a Worker")
    return resolve(worker)(llm_config, **options)
