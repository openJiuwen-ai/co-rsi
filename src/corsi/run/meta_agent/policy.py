"""Explicit numeric permissions; a diagnosis never grants itself new authority."""

import copy
import math

PROMPT_PARAMETER = "orchestrator.operators.optimize.config.repair"


def at(value, path):
    for part in path.split("."):
        value = value[part]
    return value


def flatten(value, prefix="", *, strict=False):
    if not isinstance(value, dict) or not value:
        return {prefix: value}
    result = {}
    for key, item in value.items():
        if not isinstance(key, str) or (strict and "." in key):
            raise ValueError("Configuration keys must be plain path segments")
        result.update(flatten(item, f"{prefix}.{key}" if prefix else key, strict=strict))
    return result


def allowed_path(path):
    if path == PROMPT_PARAMETER:
        return True
    parts = path.split(".")
    if parts[:1] == ["loop"]:
        return path in {"loop.stage_timeout", "loop.max_retries"} or (
            len(parts) == 3 and parts[1] == "concurrency" and parts[2] in {"max_active_workers", "max_operator_calls"}
        )
    return (
        len(parts) == 5
        and parts[:2] == ["orchestrator", "operators"]
        and parts[2] == "rollout"
        and parts[3] == "config"
        and parts[4] in {"batch_size", "num_samples"}
    )


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def canonical_patch(patch, policy):
    """Accept either Recipe nesting or exclusively authorized flat parameter names."""
    if not isinstance(patch, dict):
        raise ValueError("Patch must be a mapping")
    if not any(isinstance(key, str) and "." in key for key in patch):
        return copy.deepcopy(patch)
    if any(key not in policy or not allowed_path(key) for key in patch):
        raise ValueError("Flat patches must contain only authorized parameter names; mixed forms are forbidden")
    result = {}
    for key, value in patch.items():
        if key == PROMPT_PARAMETER and policy[key].get("type") == "prompt":
            from library.common.operators.optimize.meta_prompt_repair import validate_repair

            validate_repair(value, policy[key]["max_chars"])
        elif not number(value):
            raise ValueError("Flat patch values must be finite numbers")
        parts, node = key.split("."), result
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = value
    return result


def validate_policy(policy):
    if not isinstance(policy, dict) or not policy:
        raise ValueError("An explicit nonempty allowlist is required")
    for path, rule in policy.items():
        if not allowed_path(path) or not isinstance(rule, dict):
            raise ValueError(f"Forbidden meta agent parameter: {path}")
        if path == PROMPT_PARAMETER:
            if set(rule) != {"group", "type", "max_chars"} or rule.get("type") != "prompt":
                raise ValueError("Prompt permission needs a group and max_chars at most 300")
            if not isinstance(rule.get("group"), str) or not rule["group"]:
                raise ValueError("Prompt permission needs a group and max_chars at most 300")
            if type(rule.get("max_chars")) is not int:
                raise ValueError("Prompt permission needs a group and max_chars at most 300")
            if not 0 < rule["max_chars"] <= 300:
                raise ValueError("Prompt permission needs a group and max_chars at most 300")
            continue
        if set(rule) - {"group", "min", "max", "max_relative", "step"}:
            raise ValueError("Unknown permission field")
        if not isinstance(rule.get("group"), str) or not rule["group"]:
            raise ValueError("Each permission requires a parameter group")
        if not all(number(rule.get(k)) for k in ("min", "max")):
            raise ValueError("Finite absolute bounds are required")
        if rule["min"] < 0 or rule["min"] > rule["max"]:
            raise ValueError("Invalid parameter bounds")
        if not number(rule.get("max_relative", 0.2)) or not 0 < rule.get("max_relative", 0.2) <= 0.2:
            raise ValueError("Relative change must be between 0 and 20 percent")
        if "step" in rule and (type(rule["step"]) is not int or rule["step"] <= 0):
            raise ValueError("Integer step must be positive")
    return copy.deepcopy(policy)


def check_patch(before, after, patch, policy):
    validate_policy(policy)
    if PROMPT_PARAMETER in policy and at(before, PROMPT_PARAMETER) != at(after, PROMPT_PARAMETER):
        from library.common.operators.optimize.meta_prompt_repair import validate_repair

        if before["orchestrator"].get("use") != "default":
            raise ValueError("Prompt repair currently requires the default serial orchestrator")
        binding = before["orchestrator"]["operators"]["optimize"]
        if (binding.get("module"), binding.get("name")) != (
            "library.common.operators.optimize.meta_prompt_repair",
            "MetaPromptRepair",
        ):
            raise ValueError("Prompt repair requires the managed MetaPromptRepair operator")
        repair = validate_repair(at(patch, PROMPT_PARAMETER), policy[PROMPT_PARAMETER]["max_chars"])
        expected = copy.deepcopy(before)
        expected["orchestrator"]["operators"]["optimize"]["config"]["repair"] = repair
        if expected != after:
            raise ValueError("Prompt repair cannot include implicit or unrelated changes")
        if patch != {"orchestrator": {"operators": {"optimize": {"config": {"repair": repair}}}}}:
            raise ValueError("Prompt repair must be the only modified parameter")
        return {PROMPT_PARAMETER: dict(before=at(before, PROMPT_PARAMETER), after=repair)}
    old, new, proposed = flatten(before), flatten(after), flatten(patch, strict=True)
    changed = {key for key in old.keys() | new.keys() if old.get(key) != new.get(key)}
    if not changed or len(changed) > 2 or changed != set(proposed):
        raise ValueError("Patch must change one or two effective leaf fields without implicit changes")
    groups = set()
    for key in changed:
        if key not in policy or key not in old or key not in new:
            raise ValueError(f"Parameter is not authorized: {key}")
        a, b, rule = old[key], new[key], policy[key]
        if not number(a) or not number(b) or type(a) is not type(b):
            raise ValueError("Parameter type must remain numeric and unchanged")
        if not rule["min"] <= b <= rule["max"]:
            raise ValueError("Parameter exceeds absolute bounds")
        delta = abs(b - a)
        if type(a) is int:
            step = rule.get("step")
            if step is None or delta % step:
                raise ValueError("Integer changes require an explicit discrete step")
            # A single explicitly authorized step permits transitions such as 0 -> 1.
            limit = max(step, abs(a) * rule.get("max_relative", 0.2))
        else:
            limit = abs(a) * rule.get("max_relative", 0.2)
        if delta > limit + 1e-12:
            raise ValueError("Parameter change is too large")
        groups.add(rule["group"])
    if len(groups) != 1:
        raise ValueError("One patch must serve one parameter group")
    return {key: {"before": old[key], "after": new[key]} for key in sorted(changed)}
