# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Source Target overlays one versioned core module on an immutable upstream tree."""

import shutil
from pathlib import Path

from corsi.agents.codex import execution_options as fixed_execution_options
from corsi.agents.codex import normalize_options as normalize_fixed
from corsi.agents.codex.source.build import load_environment

CORE_FILE = "codex-rs/core/src/session/world_state.rs"


def normalize_options(config, *, base_dir=None):
    config = dict(config)
    directory = config.pop("source_environment", None)
    expected = config.pop("source_build_identity", None)
    if not isinstance(directory, str) or not directory:
        raise ValueError("codex-source requires an explicit source_environment from corsi agent setup")
    directory = Path(directory)
    if not directory.is_absolute():
        directory = Path(base_dir or Path.cwd()) / directory
    directory = directory.resolve()
    current = load_environment(directory)
    if expected is not None and expected != current:
        raise ValueError("Frozen Codex source build identity differs from the prepared environment")
    return dict(
        normalize_fixed(config, base_dir=base_dir),
        source_environment=str(directory),
        source_build_identity=current,
    )


def execution_options(config):
    return dict(
        fixed_execution_options(config),
        source_environment=config["source_environment"],
        source_build_identity=config["source_build_identity"],
    )


def materialize_benchmark(destination, *, source_environment):
    directory = Path(source_environment)
    load_environment(directory)
    destination = Path(destination)
    path = destination / CORE_FILE
    path.parent.mkdir(parents=True)
    shutil.copyfile(directory / "upstream" / CORE_FILE, path)
    return destination


def validate_candidate(files, config):
    if set(files) - {CORE_FILE, "components.yaml"} or CORE_FILE not in files:
        raise ValueError("Codex source candidate must contain the registered core module")
    if not files[CORE_FILE].content.decode("utf-8").strip():
        raise ValueError("Codex source candidate module must be nonempty")
