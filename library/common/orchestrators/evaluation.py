# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Independent evaluation requires no evolution operators or Worker."""

from library.common.orchestrators.default import Orchestrator as Orchestrator
from library.common.orchestrators.default import normalize_config as normalize_config
from library.common.orchestrators.default import prepare as prepare

configurable_operators = ()


def validate_loop(config, loop):
    if loop["max_attempts"] != 0:
        raise ValueError("Evaluation-only orchestration requires loop.max_attempts=0")
