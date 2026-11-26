# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Built-in orchestration entry points; policies live beside their algorithms."""

BUILTINS = {
    "evaluation": "library.orchestrators.evaluation",
    "default": "library.orchestrators.default",
    "tree_exploration": "library.orchestrators.tree_exploration",
    "artifact_group": "library.orchestrators.artifact_group",
    "batch": "library.orchestrators.batch",
    "population": "library.orchestrators.gepa.orchestrator",
    "ace": "library.orchestrators.ace.orchestrator",
    "ahe": "library.orchestrators.ahe.orchestrator",
    "rrsi": "library.orchestrators.rrsi",
}


def legacy_flow(*, batch=None, population=None, ace=None, ahe=None):
    """Keep direct Kernel callers compatible while Recipe uses one entry point."""
    modes = {
        key: value
        for key, value in dict(batch=batch, population=population, ace=ace, ahe=ahe).items()
        if value is not None
    }
    if len(modes) > 1:
        raise ValueError("Conflicting orchestration algorithms")
    use, config = next(iter(modes.items()), ("default", {}))
    return dict(use=use, config=config)
