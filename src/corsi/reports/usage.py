# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Compatibility import for :mod:`corsi.views.usage`."""

import sys

from corsi.views import usage

sys.modules[__name__] = usage
