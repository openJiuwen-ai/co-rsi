# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Task-owned artifact checks invoked through the managed Filter interface."""

import importlib
import inspect

from corsi.contracts.interfaces import FilterOperator
from corsi.contracts.models import Decision
from corsi.substrate.configuration import fields


class TaskFunctionFilter(FilterOperator):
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
            raise ValueError("Filter function requires module and name")
        self.function = importlib.import_module(function["module"])
        for part in function["name"].split("."):
            self.function = getattr(self.function, part)
        if not callable(self.function):
            raise ValueError("Task Filter function must be callable")
        self.parameters = {} if parameters is None else parameters
        if not isinstance(self.parameters, dict):
            raise ValueError("Filter parameters must be a mapping")
        inspect.signature(self.function).bind(None, None, None, None, None, **self.parameters)

    def check(self, parent, candidate, diff, rollout, ctx):
        result = self.function(parent, candidate, diff, rollout, ctx, **self.parameters)
        if not isinstance(result, Decision):
            raise ValueError("Task Filter function must return Decision")
        return result
