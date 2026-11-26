# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Compatibility import for :mod:`corsi.views.reading_view`."""

import sys

from corsi.views import reading_view

sys.modules[__name__] = reading_view
