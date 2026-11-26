# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Use native Worker feedback to improve the current instruction."""

from corsi.adapters.workers.workspace.candidate_bridge import edit_candidate
from corsi.contracts.interfaces import OptimizeOperator
from corsi.orchestration.native_worker import CapabilityWorker
from corsi.substrate.configuration import fields


class NativeOptimize(OptimizeOperator):
    retry_safe = False
    required_capabilities = ("model",)

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    def optimize(self, candidate, diagnosis, ctx):
        edit_candidate(
            candidate,
            CapabilityWorker(ctx),
            "Improve only the existing system prompt using this Train diagnosis. "
            "Use native file tools to read, edit and verify; do not hardcode benchmark answers.\n"
            + diagnosis.summary,
        )
