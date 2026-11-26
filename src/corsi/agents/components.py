# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Trusted component declarations, resolved before candidate code is executed."""

import re
from pathlib import Path

import yaml

from corsi.contracts.models import ScopeSpec, validate_relative_path
from corsi.substrate.storage.scope_guard import ScopeGuard

DEFAULT_FILE = Path(__file__).parent / "miniagent/resources.yaml"


class Loader(yaml.SafeLoader):
    pass


def _mapping(loader, node):
    result = {}
    for key, value in node.value:
        key = loader.construct_object(key, deep=True)
        if not isinstance(key, str) or key in result:
            raise ValueError("Resource YAML keys must be unique strings")
        result[key] = loader.construct_object(value, deep=True)
    return result


Loader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)


def read_yaml(content):
    return yaml.load(content, Loader=Loader)


def rules(value=None):
    value = read_yaml(DEFAULT_FILE.read_bytes()) if value is None else value
    if not isinstance(value, dict) or not value:
        raise ValueError("components must be a nonempty mapping")
    result = {}
    for name, paths in value.items():
        if (
            not isinstance(name, str)
            or not re.fullmatch(r"[a-z][a-z0-9_]*", name)
            or not isinstance(paths, list)
            or not paths
            or any(not isinstance(p, str) for p in paths)
            or len(paths) != len(set(paths))
        ):
            raise ValueError("Components require distinct names and nonempty path lists")
        for path in paths:
            validate_relative_path(path)
            if (
                "*" in path
                and path != "skills/*/SKILL.md"
                and (not path.endswith("/**") or "*" in path[:-3])
            ):
                raise ValueError(f"Unsupported resource path: {path}")
            if path == "components.yaml":
                raise ValueError("The frozen component declaration is not editable: " + path)
        ScopeGuard(ScopeSpec(paths))
        result[name] = list(paths)
    # Ambiguous file ownership would make permissions and transfer misleading.
    names = list(result)
    for i, name in enumerate(names):
        for other in names[i + 1 :]:
            for left in result[name]:
                for right in result[other]:
                    if _overlap(left, right):
                        raise ValueError(f"Component paths overlap: {left} and {right}")
    return result


def _covers(upper, lower):
    if "*" not in lower:
        return ScopeGuard(ScopeSpec([upper])).resolve(lower) == "editable"
    return upper == lower or (upper.endswith("/**") and lower.startswith(upper[:-2]))


def _overlap(left, right):
    if _covers(left, right) or _covers(right, left):
        return True
    for glob, directory in ((left, right), (right, left)):
        parts = directory.split("/")
        if (
            glob == "skills/*/SKILL.md"
            and len(parts) == 3
            and parts[0] == "skills"
            and parts[-1] == "**"
        ):
            return True
    return False


def resource_files(source):
    """List regular files from a bundled seed using the staging exclusions."""
    source = Path(source)
    for path in source.rglob("*"):
        relative = path.relative_to(source)
        if (
            "__pycache__" not in relative.parts
            and path.suffix not in (".pyc", ".pyo")
            and not path.is_symlink()
            and path.is_file()
        ):
            yield relative.as_posix()


def read_component_file(path):
    """Read the same bounded declaration for experiment loading and inspection."""
    with Path(path).open("rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ValueError("Component declaration exceeds size limit")
    try:
        value = read_yaml(raw)
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid resource declaration YAML: {Path(path).name}") from exc
    return rules(value), raw


def backend_rules(selected, explicit=None):
    """The registered manifest is the upper bound for each experiment category."""
    manifest = Path(__file__).parent / selected.resource_manifest
    upper = rules(read_yaml(manifest.read_bytes()))
    if explicit is None:
        return upper
    declared = rules(explicit)
    for name, paths in declared.items():
        allowed_paths = upper.get(name, ())
        for path in paths:
            if not any(_covers(allowed, path) for allowed in allowed_paths):
                raise ValueError(
                    f"Resource {name}: {path} is outside the registered Harness declaration for this category"
                )
    return declared


def snapshot_rules(files):
    """Transfers and reports use the declaration frozen in the run's root."""
    return rules(read_yaml(files["components.yaml"].content))


def component_for(path, declarations=None):
    for name, paths in rules(declarations).items():
        if ScopeGuard(ScopeSpec(paths)).resolve(path) == "editable":
            return name
    return None


def validate_agent(content):
    """Only resource selections belong in candidate Agent configuration."""
    config = read_yaml(content)
    if not isinstance(config, dict) or set(config) - {
        "prompts",
        "tools",
        "skills",
        "rails",
        "sub_agents",
    }:
        raise ValueError(
            "agent.yaml permits resource selections only; model and execution controls are trusted"
        )
    prompts = config.get("prompts", {})
    if not isinstance(prompts, dict) or set(prompts) - {"system"}:
        raise ValueError("Invalid Agent prompt selections")
    for path in prompts.values():
        validate_relative_path(path)
        if not path.startswith("prompts/") or "*" in path:
            raise ValueError("Agent prompts must select files under prompts/")
    for key in ("tools", "skills", "rails", "sub_agents"):
        names = config.get(key, [])
        if (
            not isinstance(names, list)
            or any(
                not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", name)
                for name in names
            )
            or len(names) != len(set(names))
        ):
            raise ValueError("Agent resource selections must be distinct simple names")
    return config


def component_names(value, label, *, allow_empty=False, declarations=None):
    supported = rules(declarations)
    if (
        not isinstance(value, list)
        or any(not isinstance(item, str) or item not in supported for item in value)
        or len(set(value)) != len(value)
        or (not value and not allow_empty)
    ):
        raise ValueError(
            label + " must contain distinct declared resources: " + ", ".join(supported)
        )
    return value


def validate_evolution_resources(policy, declarations=None, *, allow_subtrees=False):
    """Check selected categories and module paths against the declared resource limit."""
    declared = rules(declarations)
    editable = component_names(
        policy["editable_components"], "editable_components", declarations=declared
    )
    readonly = component_names(
        policy["readonly_components"],
        "readonly_components",
        allow_empty=True,
        declarations=declared,
    )
    if set(editable) & set(readonly):
        raise ValueError("Editable and readonly resources must be disjoint")
    if "modules" not in policy:
        return editable, readonly
    modules = policy["modules"]
    if not isinstance(modules, dict):
        raise ValueError("evolution.modules must map module names to exact file lists")
    allowed = ScopeGuard(ScopeSpec([path for name in editable for path in declared[name]]))
    for name, paths in modules.items():
        if (
            not isinstance(name, str)
            or not name.strip()
            or not isinstance(paths, list)
            or not paths
        ):
            raise ValueError("Evolution modules require names and nonempty file lists")
        for path in paths:
            validate_relative_path(path)
            if (
                "*" in path
                and (not allow_subtrees or not path.endswith("/**") or path.count("*") != 2)
            ) or allowed.resolve(path) != "editable":
                raise ValueError("Evolution module file is outside editable components")
    return editable, readonly
