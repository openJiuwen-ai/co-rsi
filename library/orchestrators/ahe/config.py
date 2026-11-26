# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""AHE configuration validation."""

import math

from corsi.substrate.configuration import ConfigurationError, fields, integer


def normalize_ahe(config):
    result = fields(
        config,
        dict(
            max_steps=10,
            target_score=1.0,
            use_debugger=True,
            debugger_max_tasks=90,
            max_evidence_chars=30000,
        ),
    )
    for key in ("max_steps", "debugger_max_tasks", "max_evidence_chars"):
        integer(result[key], key, 1)
    if type(result["use_debugger"]) is not bool:
        raise ConfigurationError("use_debugger", "Expected a boolean")
    if type(result["target_score"]) not in (int, float) or not math.isfinite(
        result["target_score"]
    ):
        raise ConfigurationError("target_score", "Expected a finite score")
    return result


def prepare(config, *, operators, tasks, model, **requirements):
    config = normalize_ahe(config)
    train_ids = [t.task_id for t in tasks if t.split == "train"]
    if not train_ids or len(set(train_ids)) != len(train_ids):
        raise ValueError("AHE requires nonempty unique Train tasks")
    if config["use_debugger"] and model is None:
        raise ValueError("AHE use_debugger requires a worker model")
    if (
        operators["optimize"].get("config", {}).get("optimization_object", {}).get("kind")
        != "harness"
    ):
        raise ValueError("AHE requires an explicit harness optimization object")
    return config, {"ahe": config}, False


def validate_recipe(config, *, worker):
    if config["use_debugger"] and worker is None:
        raise ConfigurationError("worker", "AHE use_debugger requires a worker model")
