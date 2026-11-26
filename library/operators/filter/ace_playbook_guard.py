# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
from corsi.contracts.models import Decision
from library.operators._shared.ace.playbook import split
from library.operators.filter.syntax_check import SyntaxCheck


class ACEPlaybookGuard(SyntaxCheck):

    def check(self, parent, candidate, diff, rollout, ctx):
        for change in diff:
            if change.path not in parent.files or change.path not in candidate.files:
                return Decision(False, "ACE requires an existing instruction file")
            if (
                split(parent.files[change.path].decode("utf-8"))[0]
                != split(candidate.files[change.path].decode("utf-8"))[0]
            ):
                return Decision(False, "ACE must preserve native instruction prefix")
        return Decision(True, "ACE update is structurally valid; no score gate")
