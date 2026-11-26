# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Compare an editor's declared paths with the framework's actual diff."""

from corsi.contracts.interfaces import FilterOperator
from corsi.contracts.models import Decision
from corsi.contracts.validation import InvalidOperatorOutput
from corsi.substrate.configuration import fields


class DeclaredChangePathsFilter(FilterOperator):
    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    def check(self, parent, candidate, diff, rollout, ctx):
        return compare_paths(ctx.inputs["declared_paths"], diff)


def compare_paths(declared, diff):
    if not isinstance(declared, (list, tuple)) or any(
        not isinstance(path, str) for path in declared
    ):
        raise InvalidOperatorOutput("Expected a sequence of declared paths")
    actual = {change.path for change in diff}
    if len(set(declared)) == len(declared) and actual == set(declared):
        return Decision(True, "Declared paths match actual changes")
    return Decision(False, "Declared paths differ from actual changes")
