# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Standalone ModularRSI module router ReadOperator."""

from __future__ import annotations

import fnmatch
from typing import ClassVar, Literal

from corsi.contracts.models import OperatorContext
from corsi.orchestration.search.queries import failed_scratch_for_parent


def _matches_any(path: str, globs: tuple[str, ...]) -> bool:
    for pattern in globs:
        if fnmatch.fnmatch(path, pattern):
            return True
    return False


class ModularRSIModuleRouter:
    """Prioritize candidate module paths using visible files, failed scratch history and Insights."""

    permission: ClassVar[Literal["readonly"]] = "readonly"
    execution_mode: ClassVar[Literal["in_process", "subprocess"]] = "in_process"
    writes_insights: ClassVar[bool] = False
    required_capabilities: ClassVar[tuple[str, ...]] = ()

    def __init__(self, *, max_paths: int = 2, allowed_globs: tuple[str, ...] = ()) -> None:
        self.max_paths = max(1, int(max_paths))
        self.allowed_globs = tuple(allowed_globs)

    def run(self, request: object, ctx: OperatorContext) -> tuple[str, ...]:
        """Return prioritized target module paths for downstream Diagnosis/Editing."""
        req = request if isinstance(request, dict) else {}
        parent_view = req.get("parent_view")
        if parent_view is None:
            return ()
        all_paths = tuple(sorted(parent_view.files))
        globs = tuple(req.get("allowed_globs") or self.allowed_globs)
        if globs:
            filtered = tuple(path for path in all_paths if _matches_any(path, globs))
            all_paths = filtered
        if not all_paths:
            return ()
        fail_counts: dict[str, int] = dict.fromkeys(all_paths, 0)
        if ctx.state is not None:
            failed = failed_scratch_for_parent(ctx.state, parent_view.snapshot_id, limit=12)
            for rec in failed:
                for path in rec.focus_paths:
                    if path in fail_counts:
                        fail_counts[path] += 1
        ranked = sorted(all_paths, key=lambda path: (fail_counts.get(path, 0), path))
        return tuple(ranked[: self.max_paths])
