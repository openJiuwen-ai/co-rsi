# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Paper task's compile, evidence, structure and diff checks."""

from library.operators.filter.paper import PaperIntegrityGuard


def check_artifact(parent, candidate, diff, rollout, ctx, **parameters):
    # Share the original task checks so specialized and generic entry points agree.
    return PaperIntegrityGuard(**parameters).check(parent, candidate, diff, rollout, ctx)
