# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Admit complete comparable evaluations without requiring aggregate improvement."""

from corsi.contracts.models import Decision
from library.operators.gate.simple_hillclimb_gate import SimpleHillclimbGate


class PopulationAdmissionGate(SimpleHillclimbGate):
    def decide(self, candidate_val, parent_val, ctx):
        super().decide(candidate_val, parent_val, ctx)
        return Decision(True, "population_admitted")
