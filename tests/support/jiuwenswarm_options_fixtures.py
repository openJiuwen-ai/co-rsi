# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared test components for jiuwenswarm options fixtures."""


def native(**options):
    return dict(
        backend="jiuwenswarm",
        source_dir="/fixed/swarm",
        python_executable="/fixed/python",
        **options,
    )
