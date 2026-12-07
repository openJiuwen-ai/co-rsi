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
        if not warn or not self._rules:
            return visible
        if paths and not visible:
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


def _pattern_probes(pattern: str) -> tuple[str, str]:
    """Build shallow and deep probe paths matching all wildcard expansions of a valid rule."""
    _compile(pattern)
    parts = pattern.split("/")
    shallow: list[str] = []
    deep: list[str] = []
    for idx, part in enumerate(parts):
        last = idx == len(parts) - 1
        if part == "**":
            if last:
                shallow.append("__probe_leaf__")
                deep.extend(("__probe_dir__", "__probe_leaf__"))
            else:
                deep.extend(("__probe_dir__", "__probe_sub__"))
        else:
            replaced_shallow = part.replace("*", "__probe_tok__")
            replaced_deep = part.replace("*", "__probe_tok_alt__")
            shallow.append(replaced_shallow)
            deep.append(replaced_deep)
    return "/".join(shallow), "/".join(deep)


def _patterns_overlap(left: str, right: str) -> bool:
    left_re = _compile(left)
    right_re = _compile(right)
    for probe in _pattern_probes(left):
        if right_re.fullmatch(probe) is not None:
            return True
    for probe in _pattern_probes(right):
        if left_re.fullmatch(probe) is not None:
            return True
    return False


def validate_subscope_containment(
    stage_scope: dict,
    root_scope: dict,
    *,
    stage_id: str = "",
) -> None:
    """Enforce Invariant I-1: stage editable rules must be strictly within root editable Scope."""
    root_spec = ScopeSpec(
        editable_globs=tuple(root_scope.get("editable", ())),
        readonly_globs=tuple(root_scope.get("readonly", ())),
        no_access_globs=tuple(root_scope.get("no_access", ())),
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ScopeWarning)
        root_guard = ScopeGuard(root_spec)

    prefix = f"stage {stage_id!r} " if stage_id else ""
    for pattern in stage_scope.get("editable", ()):
        for probe in _pattern_probes(pattern):
            resolved = root_guard.resolve(probe)
            if resolved != FileAccess.EDITABLE:
                raise ScopeConfigurationError(
                    f"{prefix}editable pattern {pattern!r} exceeds global root editable Scope "
                    f"(resolves to {resolved.value!r} on {probe!r})"
                )
    for key in ("readonly", "no_access"):
        for pattern in stage_scope.get(key, ()):
            _compile(pattern)


def narrow_scope_spec(
    root_scope: ScopeSpec,
    stage_scope: dict,
    snapshot_paths: Iterable[str] = (),
) -> ScopeSpec:
    """Project root Scope into a narrower stage ScopeSpec while keeping non-editable root files readable."""
    stage_editable = tuple(sorted(set(stage_scope.get("editable", ()))))
    stage_readonly = set(stage_scope.get("readonly", ()))
    stage_no_access = set(stage_scope.get("no_access", ()))

    merged_no_access = tuple(sorted(set(root_scope.no_access_globs) | stage_no_access))
    merged_readonly = set(root_scope.readonly_globs) | stage_readonly

    # Root editable patterns disjoint from stage_editable downgrade cleanly to readonly globs.
    for root_pat in root_scope.editable_globs:
        if not any(_patterns_overlap(root_pat, child_pat) for child_pat in stage_editable):
            merged_readonly.add(root_pat)

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ScopeWarning)
        root_guard = ScopeGuard(root_scope)
        stage_edit_guard = ScopeGuard(
            ScopeSpec(editable_globs=stage_editable, no_access_globs=merged_no_access)
        )

    # For overlapping wildcards (e.g. root 'prompts/**' narrowed to 'prompts/system.md'),
    # keep sibling existing files (e.g. 'prompts/extract.md') visible as readonly.
    for path in snapshot_paths:
        if (
            root_guard.resolve(path) == FileAccess.EDITABLE
            and stage_edit_guard.resolve(path) != FileAccess.EDITABLE
        ):
            merged_readonly.add(path)

    # Never place an explicitly editable stage rule into readonly_globs.
    merged_readonly -= set(stage_editable)

    return ScopeSpec(
        editable_globs=stage_editable,
        readonly_globs=tuple(sorted(merged_readonly)),
        no_access_globs=merged_no_access,
    )

