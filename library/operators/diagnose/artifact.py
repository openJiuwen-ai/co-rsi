# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Task-independent artifact diagnosis over existing managed model/Agent calls."""

import copy
from dataclasses import replace

from corsi.substrate.configuration import fields
from library.operators._artifact_task import TaskAgentIsolation, context, instructions
from library.operators.diagnose.agentic_diagnoser import AgenticDiagnoser
from library.operators.diagnose.llm_diagnoser import LLMDiagnoser


class ArtifactDiagnoser(LLMDiagnoser):
    @classmethod
    def normalize_config(cls, config, *, base_dir):
        result = fields(
            config, dict(history_enabled=False, history_max_queries=8, history_max_chars=12000)
        )
        cls(**result)
        return result

    def __init__(self, **config):
        super().__init__({"artifact": ["placeholder"]}, **config)

    def prepare_input(self, parent, rollout, ctx):
        return context(parent.files)

    def diagnose(self, parent, rollout, ctx):
        if rollout["split"] != "train" or rollout["snapshot_id"] != parent.snapshot_id:
            raise ValueError("Diagnosis requires this parent's public Train feedback")
        bound = copy.copy(self)
        visible = {}
        for path, raw in parent.files.items():
            try:
                raw.decode("utf-8")
            except UnicodeDecodeError:
                continue
            visible[path] = raw
        bound.components = {"artifact": list(visible)}
        return LLMDiagnoser.diagnose(bound, replace(parent, files=visible), rollout, ctx)


class ArtifactAgentDiagnoser(TaskAgentIsolation, AgenticDiagnoser):
    def diagnose(self, parent, rollout, ctx):
        bound = copy.copy(self)
        bound._task_instructions = instructions(parent.files)
        return AgenticDiagnoser.diagnose(bound, parent, rollout, ctx)

    def delivery_instructions(self, ctx):
        return self._task_instructions
