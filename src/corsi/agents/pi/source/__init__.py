# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Source-only Target for the official Pi agent event loop."""

import asyncio
import shutil
from pathlib import Path

from corsi.agents.pi import execution_options as fixed_execution_options
from corsi.agents.pi import normalize_options as normalize_fixed
from corsi.agents.pi import release_identity
from corsi.agents.source_artifact import (
    artifact_mounts,
    load_build_environment,
    source_options,
    unpack_artifact,
)

CORE_FILE = "packages/agent/src/agent-loop.ts"
SCRIPT = Path(__file__).with_name("build.sh")
ARTIFACT = Path("/opt/corsi-source/pi-runtime.tar.gz")


def load_environment(directory):
    return load_build_environment(
        directory, release=release_identity(), script=SCRIPT, label="Pi",
    )


def normalize_options(config, *, base_dir=None):
    config = dict(config)
    source = source_options(config, base_dir, backend="pi-source", load_environment=load_environment)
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
        raise ValueError("Pi source snapshot must contain the declared kernel event loop")
    if not files[CORE_FILE].content.decode("utf-8").strip():
        raise ValueError("Pi kernel event loop must be nonempty")


def task_mounts(descriptor):
    return artifact_mounts(
        descriptor, environment="CORSI_PI_SOURCE_ARTIFACTS", target=ARTIFACT, label="Pi",
    )


def checked_runtime(descriptor, private, install):
    runtime = unpack_artifact(descriptor, ARTIFACT, private / "source-runtime")
    # The upstream bundle carries the compiled Pi packages. Its few external
    # runtime imports use the official installation's locked dependencies.
    (runtime / "node_modules").symlink_to(install / "node_modules", target_is_directory=True)
    return runtime


def run_source_task():
    from corsi.agents.pi.container_entry import _run_task

    asyncio.run(_run_task(source_build=True))
