# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Opt-in catalogs for domain-specific strategies."""


def _catalog(entries):
    from corsi.kernel.registry import builtin_registry

    registry = builtin_registry()
    for stage, name, module, implementation in entries:
        registry.register(
            stage,
            name,
            module=f"library.operators.{stage}.{module}",
            implementation=implementation,
            scope="specialized",
        )
    return registry


def paper_artifact_registry():
    return _catalog(
        (
            ("diagnose", "paper_review", "paper", "PaperReviewDiagnoser"),
            ("optimize", "paper_section", "paper", "PaperSectionMutator"),
            ("filter", "paper_integrity", "paper", "PaperIntegrityGuard"),
            ("gate", "paper_paired", "paper", "PaperPairedGate"),
        )
    )



