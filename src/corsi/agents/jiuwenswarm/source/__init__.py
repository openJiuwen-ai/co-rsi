# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Explicit source Target for the pinned JiuwenSwarm Process CLI entry."""

import shutil
from pathlib import Path

from corsi.agents.jiuwenswarm import normalize_options as normalize_fixed
from corsi.agents.source_artifact import artifact_mounts, source_options

CORE_FILE = "sources/jiuwenswarm/jiuwenswarm/channels/process_cli/machine_entry.py"
ARTIFACT = Path("/opt/corsi-source/jiuwenswarm-runtime.tar.gz")


def load_environment(directory):
    from .build import load_environment as load

    return load(directory)


def normalize_options(config, *, base_dir=None):
    config = dict(config)
    if "allowed_tools" in config:
        raise ValueError("JiuwenSwarm source Target keeps its fixed peripheral tool selection")
    def environment_for_image(directory):
        return dict(load_environment(directory), task_image=config.get("container_image"))

    source = source_options(config, base_dir, backend="jiuwenswarm-source", load_environment=environment_for_image)
    result = normalize_fixed(config, base_dir=base_dir)
    if not result.get("container_image"):
        raise ValueError("JiuwenSwarm source Target requires a Broker Task image")
    return dict(result, **source)


def execution_options(config):
    from corsi.adapters.shared.native_options import native_options

    fixed = dict(config, backend="jiuwenswarm")
    result = native_options(fixed)
    for key in ("source_dir", "python_executable"):
        result.pop(key, None)
    return dict(result, source_environment=config["source_environment"],
                source_build_identity=config["source_build_identity"])


def materialize_benchmark(destination, *, source_environment):
    load_environment(source_environment)
    path = Path(destination) / CORE_FILE
    path.parent.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(Path(source_environment) / "upstream" / CORE_FILE, path)
    return Path(destination)


def validate_candidate(files, config):
    if set(files) - {CORE_FILE, "components.yaml"} or CORE_FILE not in files:
        raise ValueError("JiuwenSwarm source snapshot requires its declared Process CLI entry")
    if not files[CORE_FILE].content.decode("utf-8").strip():
        raise ValueError("JiuwenSwarm Process CLI source must be nonempty UTF-8")


def task_mounts(descriptor):
    return artifact_mounts(descriptor, environment="CORSI_JIUWENSWARM_SOURCE_ARTIFACTS",
                           target=ARTIFACT, label="JiuwenSwarm")


def run_source_task():
    from corsi.agents.jiuwenswarm.container_entry import main

    main(source_build=True)
