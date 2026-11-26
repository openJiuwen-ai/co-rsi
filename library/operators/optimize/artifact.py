# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Reusable artifact strategies; tasks own knowledge/goals."""

import copy

from corsi.contracts.validation import InvalidOperatorOutput
from library.operators._artifact_task import (
    TaskAgentIsolation,
    check_readonly,
    context,
    files_of,
    instructions,
    matches,
)
from library.operators.optimize.agentic_mutator import AgenticMutator
from library.operators.optimize.llm_patch_mutator import LLMPatchMutator


class ArtifactPatch(LLMPatchMutator):
    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return super().normalize_config(
            {"objective": "Improve the artifact according to its task context.", **config},
            base_dir=base_dir,
        )

    def __init__(self, objective="Improve the artifact according to its task context.", **config):
        super().__init__(objective, **config)

    def extend_input(self, data, candidate, diagnosis, ctx):
        check_readonly(candidate)
        return dict(data, **context(files_of(candidate)))


class ArtifactAgent(TaskAgentIsolation, AgenticMutator):
    def optimize(self, candidate, diagnosis, ctx):
        check_readonly(candidate)
        bound = copy.copy(self)
        bound._task_instructions = instructions(files_of(candidate))
        return AgenticMutator.optimize(bound, candidate, diagnosis, ctx)

    def delivery_instructions(self, ctx):
        return self._task_instructions


class _Proposal:
    def __init__(self, candidate, files, patterns):
        self.candidate, self.files, self.patterns = candidate, dict(files), patterns

    def access(self, path):
        return (
            "editable"
            if (
                self.candidate.access(path) == "editable"
                and any(matches(path, pattern) for pattern in self.patterns)
            )
            else "readonly"
        )

    @property
    def parent_id(self):
        return self.candidate.parent_id

    def list_paths(self):
        return tuple(self.files)

    def read_bytes(self, path):
        return self.files[path]

    def write_bytes(self, path, content):
        if self.access(path) != "editable":
            raise InvalidOperatorOutput(f"Agent cannot edit another role's path: {path}")
        self.files[path] = content

    def delete(self, path):
        if self.access(path) != "editable":
            raise InvalidOperatorOutput(f"Agent cannot delete another role's path: {path}")
        del self.files[path]
