# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Compatibility module for the native LocalTarget implementation.

Keep module identity shared so existing patch points and subclasses continue to
use the same execution dependencies.
"""

import sys

from corsi.adapters.targets import local

sys.modules[__name__] = local
