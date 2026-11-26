# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Component policy validation and bounded staged edits shared by strategies."""

from corsi.agents.components import rules, validate_evolution_resources
from corsi.agents.registry import normalize_resource_validator, resource_validator
from corsi.contracts.models import ScopeSpec
from corsi.substrate.configuration import fields, integer, text
from corsi.substrate.storage.scope_guard import ScopeGuard


class _Config:
    retry_safe = False
    required_capabilities = ("model",)

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        value = dict(config)
        reference = value.pop("resource_validator", None)
        predecessor = value.pop("resource_backend", None)
        result = fields(value, {}, ("policy", "declarations"))
        if reference is not None or predecessor is not None:
            result["resource_validator"] = normalize_resource_validator(
                reference, legacy_backend=predecessor
            )
        result["declarations"] = rules(result["declarations"])
        from corsi.compatibility import aliases

        source = aliases(result["policy"], {"observable_components": "readonly_components"})
        policy = fields(
            source,
            dict(
                edit_budget=4,
                max_evidence_chars=30000,
                modules={},
                objective="Improve general task solving using Train evidence; never hardcode answers.",
            ),
            ("strategy", "editable_components", "readonly_components"),
        )
        if policy["strategy"] != "component_rca":
            raise ValueError("Component adapters require component_rca policy")
        validate_evolution_resources(policy, result["declarations"])
        integer(policy["edit_budget"], "edit_budget", 1)
        integer(policy["max_evidence_chars"], "max_evidence_chars", 1)
        text(policy["objective"], "objective")
        result["policy"] = policy
        return result

    def __init__(self, **config):
        config = self.normalize_config(config, base_dir=None)
        self.policy, self.declarations = config["policy"], config["declarations"]
        self.validate_resource = resource_validator(config.get("resource_validator"))

    def mapping(self, paths):
        if self.policy["modules"]:
            return {name: sorted(set(paths)) for name, paths in self.policy["modules"].items()}
        result = {}
        for name in self.policy["editable_components"]:
            guard = ScopeGuard(ScopeSpec(self.declarations[name]))
            found = sorted(path for path in paths if guard.resolve(path) == "editable")
            if found:
                result[name] = found
        if not result:
            raise ValueError("No concrete editable component files are available")
        return result
