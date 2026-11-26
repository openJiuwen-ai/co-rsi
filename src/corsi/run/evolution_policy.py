# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Validate the editable resources and method settings for Harness evolution."""

from corsi.agents.components import validate_evolution_resources
from corsi.run.native_methods import METHODS
from corsi.substrate.configuration import fields, integer, text


_REQUIRED = ("strategy", "editable_components", "readonly_components")


def _defaults(strategy):
    if not isinstance(strategy, str):
        raise ValueError("Unsupported evolution strategy")
    common = dict(edit_budget=4, max_evidence_chars=30000)
    if strategy == "skillopt_fast":
        defaults = dict(
            common, reflection_minibatch_size=8, merge_batch_size=8, success_threshold=0.0
        )
    elif strategy in ("bounded_patch", "component_rca"):
        defaults = dict(
            common,
            objective="Improve general task solving using Train evidence; never hardcode answers.",
            modules={},
        )
    else:
        if strategy not in METHODS:
            raise ValueError("Unsupported evolution strategy")
        defaults = dict(
            common,
            objective="Improve reusable task solving using Train evidence.",
            modules={},
        )
    return defaults


def allowed_fields(strategy):
    return (*_REQUIRED, *_defaults(strategy))


def normalize(config, declarations=None):
    from corsi.compatibility import aliases

    config = aliases(config, {"observable_components": "readonly_components"})
    if not isinstance(config, dict):
        raise ValueError("evolution must be a mapping")
    strategy = config.get("strategy")
    result = fields(config, _defaults(strategy), _REQUIRED)
    editable, readonly = validate_evolution_resources(
        result, declarations, allow_subtrees=strategy == "ahe"
    )
    if strategy != "ahe" or result["edit_budget"] is not None:
        integer(result["edit_budget"], "edit_budget", 1)
    integer(result["max_evidence_chars"], "max_evidence_chars", 1)
    if strategy == "skillopt_fast":
        if editable != ["skill"] or readonly:
            raise ValueError("skillopt_fast can observe and edit only skill")
        integer(result["reflection_minibatch_size"], "reflection_minibatch_size", 1)
        integer(result["merge_batch_size"], "merge_batch_size", 2)
        threshold = result["success_threshold"]
        if type(threshold) not in (float, int) or not 0 <= threshold <= 1:
            raise ValueError("success_threshold must be finite and between zero and one")
    else:
        text(result["objective"], "objective")
        if strategy in METHODS:
            modules = result["modules"]
            paths = {p for values in modules.values() for p in values}
            if strategy != "ahe":
                if editable != ["prompt"] or len(paths) != 1:
                    raise ValueError("Instruction methods require one prompt file")
            if strategy == "ahe":
                if not paths:
                    raise ValueError("AHE requires explicit editable module files")
    return result
