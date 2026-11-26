# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Immutable path permissions, complete violation reports and diagnostics (S_03)."""

import re
import warnings
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Literal

from corsi.contracts.models import FileAccess, FileChange, ScopeSpec, validate_relative_path


class ScopeConfigurationError(ValueError):
    """An unsupported or unsafe rule must be corrected before using a Scope."""


class ScopeWarning(UserWarning):
    """A valid Scope configuration or view grants no file visibility."""


@dataclass(frozen=True)
class RuleMatch:
    access: FileAccess
    pattern: str


@dataclass(frozen=True)
class ScopeViolationDetail:
    """Safe to pass to an operator: rule metadata only, with no file contents."""

    path: str
    kind: Literal["added", "modified", "deleted"]
    access: FileAccess
    matched_rules: tuple[RuleMatch, ...]


def _compile(pattern: str) -> re.Pattern[str]:
    try:
        validate_relative_path(pattern)
    except ValueError as exc:
        raise ScopeConfigurationError(f"Invalid Scope rule {pattern!r}: {exc}") from exc
    if any(character in pattern for character in "?[]{}!()|+^$"):
        raise ScopeConfigurationError(f"Unsupported Scope rule syntax: {pattern!r}")
    parts = pattern.split("/")
    expression = []
    for index, part in enumerate(parts):
        last = index == len(parts) - 1
        if part == "**":
            # A trailing ** must reach a file below its preceding directory.
            expression.append(r"[^/]+(?:/[^/]+)*" if last else r"(?:[^/]+/)*")
        elif "**" in part:
            raise ScopeConfigurationError(f"** must be a complete path segment: {pattern!r}")
        else:
            expression.append(re.escape(part).replace(r"\*", "[^/]*"))
            if not last:
                expression.append("/")
    return re.compile("".join(expression))


@dataclass(frozen=True)
class ScopeGuard:
    """Validated rules fixed for one attempt; new rules require a new instance.

    Rules are compiled in priority order and do not read filesystem state.
    Configuring an empty Scope emits one combined configuration/view warning.
    Nonempty configurations warn only when preparing an empty view of existing files.
    """

    spec: ScopeSpec
    _rules: tuple[tuple[RuleMatch, re.Pattern[str]], ...] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        rules = []
        for access, patterns in (
            (FileAccess.NO_ACCESS, self.spec.no_access_globs),
            (FileAccess.READONLY, self.spec.readonly_globs),
            (FileAccess.EDITABLE, self.spec.editable_globs),
        ):
            compiled = {}
            for pattern in patterns:
                regex = _compile(pattern)
                compiled[pattern] = regex
            rules.extend(
                (RuleMatch(access, pattern), compiled[pattern]) for pattern in sorted(compiled)
            )
        object.__setattr__(self, "_rules", tuple(rules))
        if not rules:
            warnings.warn(
                "All Scope rules are empty: all paths are invisible and unmodifiable; "
                "operator views are empty.",
                ScopeWarning,
                stacklevel=2,
            )

    def matching_rules(self, path: str) -> tuple[RuleMatch, ...]:
        validate_relative_path(path)
        return tuple(rule for rule, regex in self._rules if regex.fullmatch(path) is not None)

    def resolve(self, path: str) -> FileAccess:
        matches = self.matching_rules(path)
        return matches[0].access if matches else FileAccess.HIDDEN

    def visible_paths(self, paths: Iterable[str], *, warn: bool = True) -> tuple[str, ...]:
        paths = tuple(paths)
        visible = tuple(
            path
            for path in paths
            if self.resolve(path) in (FileAccess.EDITABLE, FileAccess.READONLY)
        )
        if warn and self._rules and paths and not visible:
            warnings.warn(
                "Scope view is empty: none of the existing managed files are visible.",
                ScopeWarning,
                stacklevel=2,
            )
        return visible

    def violations(self, diff: Iterable[FileChange]) -> tuple[ScopeViolationDetail, ...]:
        violations = []
        for change in diff:
            if change.kind not in ("added", "modified", "deleted"):
                raise ValueError(f"Invalid change kind for {change.path}: {change.kind!r}")
            matches = self.matching_rules(change.path)
            access = matches[0].access if matches else FileAccess.HIDDEN
            if access != FileAccess.EDITABLE:
                violations.append(ScopeViolationDetail(change.path, change.kind, access, matches))
        return tuple(violations)
