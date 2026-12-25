# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""DarwinX complementary parent selector backed by RunState queries."""

from __future__ import annotations

from corsi.contracts.interfaces import SelectOperator
from corsi.contracts.models import ParentSelection, Selection
from corsi.orchestration.search.queries import complementary_parent_pairs


class DarwinXComplementarySelector(SelectOperator):
    """Select complementary retained parent pairs when merging is enabled."""

    retry_safe = True
    execution_mode = "in_process"

    @staticmethod
    def select(versions, history, ctx):
        del history, ctx
        if not versions:
            raise ValueError("DarwinXComplementarySelector requires at least one version")
        return Selection(parent_id=versions[-1].snapshot_id)

    def run(self, request, ctx):
        """Return a 2-parent merge selection when complementary Train scores exist."""
        if ctx.state is None:
            return super().run(request, ctx)
        retained = ctx.state.records(tiers=("retained",))
        if not retained:
            raise ValueError("DarwinXComplementarySelector requires at least one retained record")
        allow_pair = bool(getattr(request, "allow_pair", False))
        direction = str(ctx.config.get("direction", "maximize"))
        primary_metric = ctx.config.get("primary_metric")
        if allow_pair and len(retained) >= 2:
            pairs = complementary_parent_pairs(retained, top_k=1, direction=direction)
            if pairs:
                return ParentSelection(parent_ids=pairs[0], reasons=("complementary_merge", "complementary_merge"))
        top_ids = ctx.state.top_retained_ids(1, primary_metric=primary_metric, direction=direction)
        return Selection(parent_id=top_ids[0] if top_ids else retained[-1].snapshot_id)
