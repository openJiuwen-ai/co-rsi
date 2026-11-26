# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Priced target for cost-policy tests; keep legacy component source stable."""

from tests.support.recipe_components import Target


class PricedTarget(Target):
    metering = "external"
    usage_provider = "test"
    usage_model = "priced"
