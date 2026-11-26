# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Source-only Target for DSH's agent event dispatcher."""

import os
import shutil
from pathlib import Path

from corsi.agents.dsh import execution_options as fixed_execution_options
from corsi.agents.dsh import normalize_options as normalize_fixed
from corsi.agents.dsh import release_identity

from corsi.agents.source_artifact import (
    artifact_mounts,
    load_build_environment,
    source_options,
    unpack_artifact,
)

CORE_FILE = "packages/core/agent/src/dispatch.ts"
ARTIFACT = Path("/opt/corsi-source/dsh-runtime.tar.gz")


def load_environment(directory):
    return load_build_environment(
        directory, release=release_identity(), script=Path(__file__).with_name("build.sh"),
        label="DSH",
    )


def normalize_options(config, *, base_dir=None):
    config = dict(config)
    source = source_options(config, base_dir, backend="dsh-source", load_environment=load_environment)
    return dict(normalize_fixed(config, base_dir=base_dir), **source)


def execution_options(config):
    return dict(fixed_execution_options(config), source_environment=config["source_environment"],
                source_build_identity=config["source_build_identity"])


def materialize_benchmark(destination, *, source_environment):
    load_environment(source_environment)
    destination = Path(destination)
    path = destination / CORE_FILE
    path.parent.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(Path(source_environment) / "upstream" / CORE_FILE, path)
    return destination


def validate_candidate(files, config):
    if set(files) - {CORE_FILE, "components.yaml"} or CORE_FILE not in files:
        raise ValueError("DSH source snapshot must contain the declared kernel dispatcher")
    if not files[CORE_FILE].content.decode("utf-8").strip():
        raise ValueError("DSH kernel dispatcher must be nonempty")


def task_mounts(descriptor):
    return artifact_mounts(
        descriptor, environment="CORSI_DSH_SOURCE_ARTIFACTS", target=ARTIFACT, label="DSH",
    )


def checked_runtime(descriptor, private):
    runtime = unpack_artifact(descriptor, ARTIFACT, private / "source-runtime")
    launcher = runtime / "dsh"
    if launcher.is_symlink() or not launcher.is_file() or not os.access(launcher, os.X_OK):
        raise ValueError("DSH source artifact is missing its executable launcher")
    return str(launcher)


def run_source_task():
    from corsi.agents.dsh.container_entry import _run_task

    _run_task(source_build=True)
