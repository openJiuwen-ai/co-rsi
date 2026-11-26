# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Materialize fully bound v3 inputs from test fixture definitions."""

import os
from copy import deepcopy
from pathlib import Path

import yaml


def portable_experiment(resolved, destination):
    """Materialize the effective bindings and rebase runtime input references."""
    from corsi.agents.registry import harness
    from corsi.orchestration.assembly import load
    from corsi.run.evolution import compile_policy
    from corsi.run.harness import resource_declaration

    config = deepcopy(resolved["config"])
    agent = config["agent"]
    selected = harness(agent["backend"])
    if config["schema_version"] != 3:
        scope_profile = (
            dict(config, evolution=None)
            if config["orchestrator"]["use"] == "evaluation"
            else config
        )
        _, operators = compile_policy(
            scope_profile,
            selected.no_access,
            resource_declaration(
                selected, agent.get("components"), profile=agent.get("resources", "text")
            ),
            instruction_file=selected.instruction_file,
            evolution_paths=selected.evolution_paths,
            backend=agent["backend"],
        )
        config["orchestrator"]["operators"] = operators
    if (config.get("evolution") or {}).get("search") is not None:
        config["evolution"].pop("search")
    selection = resolved.get("composition")
    if selection:
        config["mode"] = selection["mode"]
        if selection["mode"] == "transfer":
            config["transfer_method"] = selection["method_id"]
    flow = config["orchestrator"]
    flow.setdefault("use", "default")
    flow["config"] = load(flow["use"]).normalize_config(flow.get("config", {}))
    config["schema_version"] = 3
    directory = Path(destination).resolve().parent
    for owner, key in (
        (config, "transfer_from"),
        (agent, "environment"),
        (agent.get("worker", {}), "environment"),
        (config["loop"].get("budget", {}), "price_file"),
    ):
        value = owner.get(key)
        if value is not None and Path(value).is_absolute():
            owner[key] = os.path.relpath(value, directory)
    splits = config["benchmark"].get("options", {}).get("splits", {})
    for split, path in splits.items():
        splits[split] = os.path.relpath(path, directory)
    return config


def write_fixture(source, destination):
    from corsi.run.experiment import load_legacy_experiment

    value = portable_experiment(load_legacy_experiment(source), destination)
    Path(destination).write_text(yaml.safe_dump(value), encoding="utf-8")
    return destination
