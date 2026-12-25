# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Standalone DarwinX merge planner ReadOperator emitting standard EditTask."""

from __future__ import annotations

from typing import ClassVar, Literal

from corsi.contracts.models import EditTask, OperatorContext, UnifiedDiff


class DarwinXMergePlanner:
    """Plan how to merge complementary changes from a secondary parent onto primary."""

    permission: ClassVar[Literal["readonly"]] = "readonly"
    execution_mode: ClassVar[Literal["in_process", "subprocess"]] = "in_process"
    writes_insights: ClassVar[bool] = False
    required_capabilities: ClassVar[tuple[str, ...]] = ()

    @staticmethod
    def run(request: object, ctx: OperatorContext) -> EditTask:
        """Build a merge EditTask preserving union wins across changed paths."""
        req = request if isinstance(request, dict) else {}
        diff_obj = req.get("diff")
        primary_view = req.get("parent_view")
        parent_ids = req.get("parent_ids")
        has_pair = isinstance(parent_ids, (tuple, list)) and len(parent_ids) >= 2
        if diff_obj is None and ctx.state is not None and has_pair:
            primary_id = str(parent_ids[0])
            secondary_id = str(parent_ids[1])
            primary_view = ctx.state.view(primary_id)
            diff_obj = ctx.state.diff(secondary_id, against=primary_id)
        changed_paths: tuple[str, ...] = ()
        patch = ""
        if isinstance(diff_obj, UnifiedDiff):
            changed_paths = tuple(change.path for change in diff_obj.files)
            patch = diff_obj.patch
        if not changed_paths and primary_view is not None:
            changed_paths = tuple(sorted(primary_view.files))[:4]
        insights = ctx.state.insights(focus_paths=changed_paths, limit=4) if ctx.state is not None else ()
        insight_lines = [f"- {item.summary}" for item in insights]
        use_llm = bool(req.get("use_llm", True))
        if use_llm and ctx.llm is not None and hasattr(ctx.llm, "ask"):
            prompt_parts = [
                f"Merge complementary changes onto paths: {', '.join(changed_paths) or '(none)'}.",
                "Preserve strengths of both parents without introducing regressions.",
            ]
            if patch:
                prompt_parts.append(f"Secondary diff:\n{patch[:3000]}")
            if insight_lines:
                prompt_parts.append("Relevant insights:\n" + "\n".join(insight_lines))
            instruction = str(ctx.llm.ask("\n\n".join(prompt_parts))).strip()
            return EditTask(focus_paths=changed_paths, instruction=instruction)
        base_note = (
            f"Merge complementary changes across {', '.join(changed_paths)} "
            "preserving union wins from both parents."
            if changed_paths
            else "Merge complementary parent improvements preserving union wins."
        )
        if patch:
            base_note = f"{base_note}\nDiff summary:\n{patch[:1200]}"
        if insight_lines:
            base_note = f"{base_note}\nInsights:\n" + "\n".join(insight_lines)
        return EditTask(focus_paths=changed_paths, instruction=base_note)
