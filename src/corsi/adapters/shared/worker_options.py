# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Resolve native Worker capabilities and operation budgets."""

from corsi.agents.registry import harness
from corsi.substrate.configuration import integer, number

OPERATIONS = ("ask", "edit")
JIUWEN_WORKER_IMAGE = "corsi-jiuwenswarm:latest"


def jiuwen_worker_execution(execution, *, local=False):
    if execution not in (None, "process", "broker", "container"):
        raise ValueError("JiuwenSwarm Worker execution must be broker or process")
    if execution is None:
        return "process" if local else "broker"
    return "broker" if execution == "container" else execution


def ahe_edit_budgets(options):
    if options.get("backend", "miniagent") != "miniagent" or "edit" not in options.get(
        "operations", OPERATIONS
    ):
        raise ValueError("AHE built-in editor requires a MiniAgent Worker with edit enabled")
    return dict(
        edit_max_turns=options.get("edit_max_turns", 30),
        edit_timeout=options.get("edit_timeout", 1200),
    )


def normalize_worker(config, normalize):
    options = dict(config)
    supported = OPERATIONS if harness(options.get("backend", "miniagent")).worker else ()
    operations = options.pop("operations", list(supported))
    if (
        not isinstance(operations, list)
        or not operations
        or any(operation not in supported for operation in operations)
        or len(set(operations)) != len(operations)
    ):
        raise ValueError("Worker operations must be unique operations supported by its Harness")
    overrides = {key: options.pop(key) for key in ("edit_max_turns", "edit_timeout") if key in options}
    if overrides and "edit" not in operations:
        raise ValueError("Edit budgets require the edit operation")
    if "edit_max_turns" in overrides:
        integer(overrides["edit_max_turns"], "edit_max_turns", 1)
    if "edit_timeout" in overrides:
        number(overrides["edit_timeout"], "edit_timeout")
    normalized = normalize(options)
    if "edit_max_turns" in overrides and "max_turns" not in normalized:
        raise ValueError("Selected Worker uses its native loop without a turn budget")
    return dict(normalized, operations=operations, **overrides)


def operation_config(config, operation):
    if operation not in config["operations"]:
        raise ValueError(f"Worker operation {operation!r} is unavailable")
    if operation != "edit":
        return config
    return dict(
        config,
        **({"max_turns": config["edit_max_turns"]} if "edit_max_turns" in config else {}),
        timeout=config.get("edit_timeout", config["timeout"]),
    )


def worker_wire_api(backend, model_api, model_name):
    if backend == "miniagent":
        from corsi.adapters.shared.request_options import uses_responses

        if uses_responses(model_api, model_name):
            return "responses"
    return harness(backend).wire_api
