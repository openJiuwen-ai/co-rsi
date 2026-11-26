# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""CO-RSI's built-in MiniAgent. No external evolution framework is required."""

import shutil
from pathlib import Path


RESOURCES = Path(__file__).with_name("resources")
NATIVE_PROFILES = ("benchmark-initial", "benchmark-evolution")
IMPLEMENTATION = "corsi-builtin-miniagent-v4"


def materialize(destination: Path, source: Path | None = None) -> Path:
    """Copy a complete harness; this is resource staging, not a version store."""
    source = RESOURCES if source is None else Path(source)
    if (
        source.is_symlink()
        or getattr(source, "is_junction", lambda: False)()
        or not source.is_dir()
    ):
        raise ValueError("Agent source must be an existing directory, not a symlink")
    for path in source.rglob("*"):
        if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
            raise ValueError("Symlinks are not supported in Agent sources")
    destination = Path(destination)
    resolved_source, resolved_dest = source.resolve(), destination.resolve()
    if (
        resolved_source == resolved_dest
        or resolved_source in resolved_dest.parents
        or resolved_dest in resolved_source.parents
    ):
        raise ValueError("Agent source and destination must be separate trees")
    shutil.copytree(
        source, destination, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo")
    )
    return destination


def benchmark_files(profile):
    """List the paths produced by materialize_benchmark without copying resources."""
    from corsi.agents.components import resource_files

    if profile != "text" and profile not in NATIVE_PROFILES:
        raise ValueError("Unknown miniagent resource profile")
    return sorted(
        path for path in resource_files(RESOURCES)
        if profile != "text" or not path.startswith("skills/")
    )


def materialize_benchmark(destination, *, profile="text"):
    """Copy the built-in candidate for the selected task profile."""
    if profile != "text" and profile not in NATIVE_PROFILES:
        raise ValueError("Unknown miniagent resource profile")
    root = materialize(destination)
    if profile == "text":
        shutil.rmtree(root / "skills")
        (root / "agent.yaml").write_text(
            "prompts: {system: prompts/system.md}\n"
            "tools: []\nskills: []\nrails: []\nsub_agents: []\n",
            encoding="utf-8",
        )
    return root


def check_resources():
    return (
        []
        if (RESOURCES / "runtime/agent.py").is_file()
        else ["Built-in miniagent resources are missing"]
    )


def __getattr__(name):
    if name == "MiniAgent":
        from .sdk import MiniAgent

        return MiniAgent
    if name == "AgentResult":
        from ._execution import AgentResult

        return AgentResult
    raise AttributeError(f"{__name__!r} has no attribute {name!r}")


def validate_container_resources(root):
    from corsi.agents.miniagent.runner import validate_directory

    validate_directory(root)
