# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Read persisted binding identities independently of implementation source."""

from copy import deepcopy


def runtime_identity(value):
    """Interpret old digest fields on runtime identity records in memory."""
    value = deepcopy(value)
    config = value["config"]
    config.pop("orchestrator_implementation", None)
    bindings = [
        config.get("target"),
        config.get("benchmark"),
        *config.get("operators", {}).values(),
    ]
    for section, field in (("model", "client"), ("experience", "operator"), ("pairwise", "evaluator"), ("batch", "score")):
        owner = config.get(section)
        if isinstance(owner, dict):
            bindings.append(owner.get(field))
    for binding in bindings:
        discard_digest(binding)
    return value


def recipe_identity(value):
    """Return the binding identity used by the current Recipe contract."""
    value = deepcopy(value)
    value.pop("orchestrator_implementation", None)
    if "implementations" in value:
        value["implementations"] = recipe_implementations(value["implementations"])
    return value


def recipe_implementations(bindings):
    """Interpret the metadata of an already published Recipe identity."""
    return {
        path: {key: value for key, value in binding.items() if key != "source_sha256"}
        for path, binding in bindings.items()
    }


def discard_digest(binding):
    if isinstance(binding, dict) and "module" in binding:
        binding.pop("source_sha256", None)
