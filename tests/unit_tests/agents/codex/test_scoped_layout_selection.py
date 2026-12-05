# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Codex core files require the source backend's scoped validator."""

import pytest

from corsi.agents.codex import validate_scoped_resources as validate_package
from corsi.agents.codex.source import validate_scoped_resources as validate_source


def test_core_files_require_codex_source_backend():
    files = {"codex-rs/core/src/session/mod.rs": b"mod runner;"}
    validate_source(files, set())
    with pytest.raises(ValueError):
        validate_package(files, set())
