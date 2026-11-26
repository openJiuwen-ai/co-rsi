# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""OPRO-inspired proposal stage using validated optimization objects."""

from library.operators.optimize._method import MethodMutator


class OPROInstructionMutator(MethodMutator):
    train_only_context = True

    object_kind = "instruction"
    method_instructions = """[OPRO: optimize]
feedback.history_results contains the actual platform-scored instruction trajectory;
use its file contents and raw scores directly, alongside the diagnostic analysis.
Generate a concise, generally applicable instruction distinct from prior proposals described
in the diagnosis. Use grounded historical comparisons and current feedback, respect the actual
metric direction, and avoid repeating failed strategies. Historical claims are uncertain when
the diagnosis says evidence is insufficient; do not invent a ranking or improvement score.
Use write/replace only on existing declared instruction paths. Do not include benchmark answers."""
