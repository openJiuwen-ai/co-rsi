# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Compatibility import for :mod:`corsi.views.catalog`."""

import sys

from corsi.views import catalog

sys.modules[__name__] = catalog
