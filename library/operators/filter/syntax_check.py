# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Compile changed Python source without executing it or writing bytecode."""

import sys

from corsi.contracts.interfaces import FilterOperator
from corsi.contracts.models import Decision, validate_relative_path


class SyntaxCheck(FilterOperator):
    retry_safe = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        from corsi.substrate.configuration import ConfigurationError, fields, integer

        result = fields(config, {"required_entries": {}, "python_version": None})
        if not isinstance(result["required_entries"], dict):
            raise ConfigurationError("required_entries", "Expected a mapping")
        for path, required in result["required_entries"].items():
            validate_relative_path(path)
            if type(required) is not bool:
                raise ConfigurationError("required_entries", "Expected boolean values")
        if result["python_version"] is not None:
            value = result["python_version"]
            if not isinstance(value, list) or len(value) != 2:
                raise ConfigurationError("python_version", "Expected [major, minor]")
            for part in value:
                integer(part, "python_version", 0)
            if tuple(value) != sys.version_info[:2]:
                raise ConfigurationError(
                    "python_version", "Filter Python version differs from target runtime"
                )
        return result

    def __init__(self, required_entries=None, python_version=None):
        self.required_entries = required_entries or {}
        for path, nonempty in self.required_entries.items():
            validate_relative_path(path)
            if type(nonempty) is not bool:
                raise ValueError("Required entry values must be booleans")
        if python_version is not None and tuple(python_version) != sys.version_info[:2]:
            raise ValueError("Filter Python version differs from target runtime")

    def check(self, parent, candidate, diff, rollout, ctx):
        for path, nonempty in self.required_entries.items():
            if path not in candidate.files or (nonempty and not candidate.files[path]):
                return Decision(False, f"Required entry missing or empty: {path}")
        checked = 0
        for change in diff:
            if change.kind == "deleted" or not change.path.endswith(".py"):
                continue
            source = candidate.files[change.path]
            if parent.files.get(change.path) == source:
                continue
            try:
                compile(source, change.path, "exec", dont_inherit=True)
            except (SyntaxError, UnicodeError, ValueError) as exc:
                return Decision(
                    False,
                    f"{change.path}:{getattr(exc, 'lineno', None)}:{getattr(exc, 'offset', None)}: {exc}",
                )
            checked += 1
        return Decision(True, f"Python syntax valid; checked_files={checked}")
