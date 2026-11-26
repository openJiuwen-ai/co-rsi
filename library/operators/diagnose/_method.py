# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Method diagnosis with an explicit validated optimization resource."""

from corsi.substrate.configuration import ConfigurationError, fields
from library.operators._shared.optimization_object import normalize_object, read_object
from library.operators.diagnose.llm_diagnoser import LLMDiagnoser

_UNSET = object()


class MethodDiagnoser(LLMDiagnoser):
    object_kind = "instruction"
    history_required = False

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        result = fields(
            config,
            dict(
                history_enabled=cls.history_required, history_max_queries=8, history_max_chars=12000
            ),
            ("components", "optimization_object"),
        )
        cls(**result)
        return result

    def __init__(
        self,
        components,
        optimization_object,
        history_enabled=_UNSET,
        history_max_queries=8,
        history_max_chars=12000,
    ):
        if history_enabled is _UNSET:
            history_enabled = self.history_required
        super().__init__(components, history_enabled, history_max_queries, history_max_chars)
        if self.history_required and not history_enabled:
            raise ConfigurationError("history_enabled", "This method requires history queries")
        self.optimization_object = normalize_object(optimization_object, self.object_kind)
        declared = {p for paths in self.components.values() for p in paths}
        if not set(self.optimization_object["paths"]) <= declared:
            raise ConfigurationError(
                "optimization_object.paths", "Paths must be declared in components"
            )

    def prepare_input(self, parent, rollout, ctx):
        read_object(parent.files, self.optimization_object)
        return dict(optimization_object=self.optimization_object)
