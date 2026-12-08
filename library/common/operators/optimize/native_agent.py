# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Use native Worker feedback to improve the current instruction."""

from corsi.adapters.workers.workspace.candidate_bridge import edit_candidate
from corsi.contracts.interfaces import OptimizeOperator
from corsi.orchestration.native_worker import CapabilityWorker
from corsi.substrate.configuration import fields, integer


class NativeOptimize(OptimizeOperator):
    retry_safe = False
    required_capabilities = ("model",)

    def __init__(self, **config):
        self.config = self.normalize_config(config, base_dir=None)

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        options = fields(
            config,
            {
                "history_enabled": False,
                "history_max_queries": 8,
                "history_max_chars": 12000,
            },
        )
        if not isinstance(options["history_enabled"], bool):
            raise ValueError("history_enabled must be a boolean")
        for key in ("history_max_queries", "history_max_chars"):
            integer(options[key], key, 1)
        return {key: options[key] for key in config}

    def optimize(self, candidate, diagnosis, ctx):
        instruction = (
            "Improve only the existing system prompt using this Train diagnosis. "
            "Use native file tools to read, edit and verify; do not hardcode benchmark answers.\n"
        )
        if self.config.get("history_enabled"):
            if ctx.history_query is None:
                raise ValueError("NativeOptimize requires the bound history query port")
            instruction += "Use history_query for published Train evidence or readable historical candidate files.\n"
        edit_candidate(
            candidate,
            CapabilityWorker(ctx),
            instruction + diagnosis.summary,
        )
