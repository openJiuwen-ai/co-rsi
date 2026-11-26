# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Compatibility adapter for the previous AHE path Filter binding."""

import json

from corsi.contracts.models import Decision
from library.operators.filter.declared_change_paths import DeclaredChangePathsFilter, compare_paths
from library.operators.filter.syntax_check import SyntaxCheck


class AHEManifestGuard(SyntaxCheck):
    def check(self, parent, candidate, diff, rollout, ctx):
        if "declared_paths" in getattr(ctx, "inputs", {}):
            return DeclaredChangePathsFilter().check(parent, candidate, diff, rollout, ctx)
        manifest = json.loads(ctx.config["ahe_manifest"])
        decision = compare_paths([change["path"] for change in manifest["changes"]], diff)
        return Decision(
            decision.accepted,
            "AHE manifest paths match actual diff"
            if decision.accepted
            else "AHE manifest paths differ from actual diff",
        )
