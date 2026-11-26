# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Importable alternate implementation for saved registry identity checks."""

from library.operators.rollout.full_or_random_sampler import FullOrRandomSampler


class AlternateSampler(FullOrRandomSampler):
    """Same interface under a different implementation identity."""
