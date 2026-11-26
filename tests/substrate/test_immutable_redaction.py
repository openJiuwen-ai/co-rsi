# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared accounting must distinguish missing usage from zero usage."""

import unittest
from types import MappingProxyType

from corsi.substrate.telemetry.log_redaction import redact


class AccountingTests(unittest.TestCase):
    def test_redacts_immutable_nested_records(self):
        result = redact(MappingProxyType({"messages": ("secret-value",)}), ["secret-value"])
        self.assertEqual(result, {"messages": ["[REDACTED]"]})
