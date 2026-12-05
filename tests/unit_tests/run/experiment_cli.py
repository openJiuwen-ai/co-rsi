# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Call the public experiment CLI and parse its JSON result."""

from tests.unit_tests.cli.commands import checked


def cli(*args, code=0):
    return checked(*args, "--format", "json", code=code)
