# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""GEPA-inspired proposal stage using validated optimization objects."""

from library.operators.optimize._method import MethodMutator


class GEPAInstructionMutator(MethodMutator):
    train_only_context = True

    object_kind = "instruction"
    method_instructions = """[GEPA: optimize]
Rewrite only the declared instruction files based on structured reflection findings. Preserve
their native format and required behavior while turning trajectory lessons into reusable guidance.
Generalize beyond individual training answers. Use write/replace only on existing declared paths."""
