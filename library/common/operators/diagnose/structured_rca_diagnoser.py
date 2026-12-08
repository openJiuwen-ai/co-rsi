# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Backward-compatible structured root-cause diagnosis strategy."""

from library.common.operators.diagnose.llm_diagnoser import (
    HISTORY_PROMPT as HISTORY_PROMPT,
)
from library.common.operators.diagnose.llm_diagnoser import (
    PROMPT_TEMPLATE as PROMPT_TEMPLATE,
)
from library.common.operators.diagnose.llm_diagnoser import (
    LLMDiagnoser,
)
from library.common.operators.diagnose.llm_diagnoser import (
    parse_diagnosis as parse_diagnosis,
)


class StructuredRCADiagnoser(LLMDiagnoser):
    """Default structured diagnosis with optional read-only history."""
