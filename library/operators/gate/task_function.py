# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Invoke a task-owned admission function through the ordinary managed Gate port."""

import importlib
import inspect

from corsi.contracts.interfaces import GateOperator
from corsi.contracts.models import Decision
from corsi.substrate.configuration import fields


class TaskFunctionGate(GateOperator):
    retry_safe = True

    @classmethod
    def implementation_dependencies(cls, config):
        return (cls(**config).function,)

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        value = fields(config, {"parameters": {}}, ("function",))
        cls(**value)
        return value

    def __init__(self, function, parameters=None):
        if (
            not isinstance(function, dict)
            or set(function) != {"module", "name"}
            or any(not isinstance(v, str) or not v for v in function.values())
        ):
            raise ValueError("Gate function requires module and name")
        self.function = importlib.import_module(function["module"])
        for part in function["name"].split("."):
            self.function = getattr(self.function, part)
        if not callable(self.function):
            raise ValueError("Task Gate function must be callable")
        self.parameters = {} if parameters is None else parameters
        if not isinstance(self.parameters, dict):
            raise ValueError("Gate parameters must be a mapping")
        inspect.signature(self.function).bind(
            None, None, pairwise=None, ctx=None, **self.parameters
        )

    def decide(self, candidate_val, parent_val, ctx):
        return self.decide_paired(candidate_val, parent_val, None, ctx)

    def decide_paired(self, candidate_val, parent_val, pairwise, ctx):
        # Exceptions propagate as managed Gate failures; they never promote a candidate.
        result = self.function(
            candidate_val, parent_val, pairwise=pairwise, ctx=ctx, **self.parameters
        )
        if not isinstance(result, Decision):
            raise ValueError("Task Gate function must return Decision")
        return result
