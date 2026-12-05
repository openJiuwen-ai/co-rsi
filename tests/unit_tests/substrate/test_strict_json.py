# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared accounting must distinguish missing usage from zero usage."""

import unittest

from corsi.substrate.json_io import load_json_strict


class AccountingTests(unittest.TestCase):
    def test_protocol_json_rejects_duplicate_keys_and_nonfinite_values(self):
        for value in ('{"x":1,"x":2}', '{"x":NaN}', '{"x":Infinity}', '{"x":-Infinity}'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                load_json_strict(value)
        self.assertEqual(
            load_json_strict('{"x":1,"nested":{"y":null}}'), {"x": 1, "nested": {"y": None}}
        )
