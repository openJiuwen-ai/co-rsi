# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""PaperReviewDiagnoser / PaperSectionMutator / PaperPairedGate / registry (I-07; PAPER-V01, V02, V16, V19, V21)."""

import pytest

from library.catalogs import paper_artifact_registry

pytestmark = pytest.mark.unit


def test_registry_scope():  # PAPER-V16
    from corsi.kernel.registry import builtin_registry

    assert builtin_registry().list(scope="specialized") == ()
    specialized = paper_artifact_registry().list(scope="specialized")
    assert {(e.stage, e.name) for e in specialized} == {
        ("diagnose", "paper_review"),
        ("optimize", "paper_section"),
        ("filter", "paper_integrity"),
        ("gate", "paper_paired"),
    }
    import importlib

    for e in specialized:
        assert hasattr(importlib.import_module(e.module), e.implementation)
