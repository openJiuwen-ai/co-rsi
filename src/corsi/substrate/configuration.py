# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Small shared checks for component-owned configuration."""

import copy
import math


class ConfigurationError(ValueError):
    def __init__(self, path, reason):
        self.path, self.reason = path, reason
        super().__init__(f"{path}: {reason}")


def fields(value, defaults, required=()):
    if not isinstance(value, dict) or any(not isinstance(k, str) for k in value):
        raise ConfigurationError("", "Expected a string-keyed mapping")
    unknown = set(value) - set(defaults) - set(required)
    if unknown:
        raise ConfigurationError(sorted(unknown)[0], "Unknown field")
    missing = set(required) - set(value)
    if missing:
        raise ConfigurationError(sorted(missing)[0], "Required field")
    result = copy.deepcopy(defaults)
    result.update(copy.deepcopy(value))
    return result


def integer(value, path, minimum=None):
    if type(value) is not int or (minimum is not None and value < minimum):
        raise ConfigurationError(path, "Invalid integer or range")
    return value


def number(value, path, minimum=0, *, inclusive=False):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ConfigurationError(path, "Expected a finite number")
    if value < minimum or (not inclusive and value == minimum):
        raise ConfigurationError(path, "Number outside allowed range")
    return value


def text(value, path):
    if not isinstance(value, str) or not value.strip():
        raise ConfigurationError(path, "Expected nonempty text")
    return value


def json_copy(value, path=""):
    """Reject Python-only values rather than silently changing their meaning."""
    if isinstance(value, dict):
        if any(not isinstance(k, str) for k in value):
            raise ConfigurationError("", "JSON keys must be strings")
        return {k: json_copy(v, f"{path}.{k}".strip(".")) for k, v in value.items()}
    if isinstance(value, list):
        return [json_copy(v, f"{path}.{i}".strip(".")) for i, v in enumerate(value)]
    if value is None or type(value) in (str, int, bool):
        return value
    if type(value) is float and math.isfinite(value):
        return value
    raise ConfigurationError(path, "Expected finite JSON data")


def stage_overrides(value, default):
    """Validate overrides and canonicalize inherited timeouts."""
    number(default, "stage_timeout")
    stages = {"select", "rollout", "diagnose", "optimize", "filter", "gate"}
    if not isinstance(value, dict):
        raise ConfigurationError("stage_overrides", "Expected a mapping")
    result = {}
    for stage, override in value.items():
        path = f"stage_overrides.{stage}"
        if stage not in stages:
            raise ConfigurationError(path, "Unknown stage")
        try:
            entry = fields(override, {}, required=("timeout",))
            number(entry["timeout"], "timeout")
        except ConfigurationError as exc:
            raise ConfigurationError(f"{path}.{exc.path}".rstrip("."), exc.reason) from exc
        if entry["timeout"] != default:
            result[stage] = entry
    return result


def active_reference(config, path):
    """Zero-attempt runs never dispatch Worker or experience model work."""
    return not (
        config.get("loop", {}).get("max_attempts") == 0
        and any(
            path == prefix or path.startswith(prefix + ".") for prefix in ("worker", "experience")
        )
    )


def concurrency_options(value):
    """Canonical names; accept historical aliases without changing their meaning."""
    if not isinstance(value, dict):
        raise ConfigurationError("concurrency", "Expected a mapping")
    value = dict(value)
    for old, new in (("calls", "max_operator_calls"), ("executions", "max_active_workers")):
        if old in value:
            old_value = value.pop(old)
            integer(old_value, "concurrency." + old, 1)
            if new in value and value[new] != old_value:
                raise ConfigurationError("concurrency." + new, "Conflicting historical alias")
            value[new] = old_value
    result = fields(value, dict(max_operator_calls=1, max_active_workers=1))
    for name, item in result.items():
        integer(item, "concurrency." + name, 1)
    return result
