# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Compose built-in orchestration policies with the public component loader."""

from collections.abc import Mapping

from corsi.kernel.recipe import RecipeError, ResolvedRecipe
from corsi.orchestration.assembly import configurable_bindings, load, operator_slots
from corsi.substrate.configuration import ConfigurationError, fields, json_copy


def normalize_recipe(mapping, *, base_dir, validation_timeout=20, registry=None,
                     components=True, cancelled=lambda: False, normalize_components, frozen=False):
    try:
        from corsi.compatibility import recipe as canonical_recipe
        value = canonical_recipe(json_copy(dict(mapping) if isinstance(mapping, Mapping) else mapping))
        value = fields(value, dict(worker=None, loop={}, experience=None, observability={}),
                       ("schema_version", "name", "target", "scope", "orchestrator", "evaluation"))
        flow = fields(value.pop("orchestrator"), dict(use="default", config={}), ("operators",))
        entry = load(flow["use"])
        operators = flow["operators"]
        frozen_fixed = {}
        if frozen and isinstance(operators, dict):
            _, fixed = operator_slots(flow["use"])
            frozen_fixed = {stage: value for stage, value in operators.items() if stage in fixed}
            operators = {stage: value for stage, value in operators.items() if stage not in fixed}
        required, fixed = configurable_bindings(flow["use"], operators)
        operators = {**operators, **fixed}
        try:
            options = entry.normalize_config(flow["config"])
        except ConfigurationError as exc:
            raise ConfigurationError("orchestrator.config" + ("." + exc.path if exc.path else ""), exc.reason) from None
        validate = getattr(entry, "validate_recipe", None)
        if validate is not None:
            validate(options, worker=value["worker"])
        from corsi.run.harness import configure_recipe_editor

        configure_recipe_editor(value, operators)
        value["operators"] = operators
    except (ConfigurationError, TypeError, ValueError) as exc:
        path = getattr(exc, "path", "orchestrator")
        raise RecipeError([dict(path=path, reason=getattr(exc, "reason", str(exc)))]) from None

    def location(path):
        return "orchestrator." + path if path.startswith("operators.") else path

    try:
        resolved = normalize_components(value, base_dir=base_dir,
            validation_timeout=validation_timeout, registry=registry,
            components=components, cancelled=cancelled,
            operator_kinds=getattr(entry, "operator_kinds", {}),
            required_operators=(*required, *fixed))
    except RecipeError as exc:
        raise RecipeError([dict(row, path=location(row["path"])) for row in exc.errors]) from None
    config = resolved.config
    for stage in config["loop"].get("stage_overrides", {}):
        if stage not in operators:
            raise RecipeError([dict(path=f"loop.stage_overrides.{stage}",
                                    reason="Stage is not called by this orchestrator")])
    validate_loop = getattr(entry, "validate_loop", None)
    if validate_loop is not None:
        try:
            validate_loop(options, config["loop"])
        except (ConfigurationError, ValueError) as exc:
            raise RecipeError([dict(path="orchestrator.config", reason=str(exc))]) from None
    operators = config.pop("operators")
    for stage, value in frozen_fixed.items():
        actual = operators[stage]
        # The CLI first resolves data without running component checks. At
        # that point the component's own metering declaration is still absent.
        expected = actual if not isinstance(value, dict) or "metering" in value else {
            key: item for key, item in actual.items() if key != "metering"}
        if value != expected:
            raise RecipeError([dict(path=f"orchestrator.operators.{stage}",
                                    reason="Frozen fixed implementation differs from the current binding")])
    config["orchestrator"] = dict(use=flow["use"], config=options, operators=operators)
    return ResolvedRecipe(config, {location(k): v for k, v in resolved.implementations.items()},
        base_dir=resolved.base_dir,
        input_resources=None if resolved.input_resources is None else
            {location(k): v for k, v in resolved.input_resources.items()})

