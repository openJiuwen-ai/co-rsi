# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared accounting must distinguish missing usage from zero usage."""

import unittest

from corsi.substrate.metering.external_usage import collect_usage


class AccountingTests(unittest.TestCase):
    def test_conflicting_or_malformed_usage_aliases_are_unknown(self):
        for source, _target in (
            ("input_tokens", "prompt_tokens"),
            ("output_tokens", "completion_tokens"),
        ):
            for value in (None, True, -1, "4", 99):
                counters = {
                    "prompt_tokens": 4,
                    "completion_tokens": 2,
                    "total_tokens": 6,
                    source: value,
                }
                with self.subTest(source=source, value=value):
                    result = collect_usage([{"usage": counters}])
                    self.assertTrue(result.usage_unknown)
                    self.assertEqual(result.total_tokens, 6)
        result = collect_usage(
            [
                {
                    "usage": {
                        "prompt_tokens": 4,
                        "completion_tokens": 2,
                        "total_tokens": 6,
                        "input_tokens": 4,
                        "output_tokens": 2,
                    }
                }
            ]
        )
        self.assertFalse(result.usage_unknown)

    def test_complete_usage_sums_calls(self):
        usage = collect_usage(
            [{"usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12}}] * 2
        )
        self.assertEqual((usage.llm_calls, usage.total_tokens), (2, 24))
        self.assertFalse(usage.usage_unknown)

    def test_missing_or_empty_usage_is_unknown(self):
        self.assertTrue(collect_usage([]).usage_unknown)
        usage = collect_usage([{"usage": {"prompt_tokens": 10}}])
        self.assertTrue(usage.usage_unknown)
        self.assertEqual(usage.missing_usage_calls, 1)

    def test_inconsistent_total_is_unknown_without_rewriting_provider_counters(self):
        usage = collect_usage(
            [{"usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 1}}]
        )
        self.assertEqual(
            (usage.prompt_tokens, usage.completion_tokens, usage.total_tokens), (100, 50, 1)
        )
        self.assertTrue(usage.usage_unknown)
        self.assertEqual(usage.missing_usage_calls, 1)

    def test_malformed_entries_and_collections_do_not_raise(self):
        for calls in (
            None,
            "invalid",
            {},
            [None],
            ["invalid"],
            [{"usage": None}],
            [{"usage": "invalid"}],
        ):
            with self.subTest(calls=calls):
                usage = collect_usage(calls)
                self.assertTrue(usage.usage_unknown)
                self.assertGreater(usage.missing_usage_calls, 0)
        usage = collect_usage(
            [
                {"usage": None},
                {"usage": {"prompt_tokens": 2, "completion_tokens": 1, "total_tokens": 3}},
            ]
        )
        self.assertEqual(
            (usage.total_tokens, usage.llm_calls, usage.missing_usage_calls), (3, 2, 1)
        )

    def test_invalid_numeric_fields_preserve_only_valid_counters(self):
        usage = collect_usage(
            [{"usage": {"prompt_tokens": True, "completion_tokens": -1, "total_tokens": 3}}]
        )
        self.assertTrue(usage.usage_unknown)
        self.assertEqual(
            (usage.prompt_tokens, usage.completion_tokens, usage.total_tokens), (0, 0, 3)
        )

    def test_explicit_zero_counters_are_known(self):
        usage = collect_usage(
            [{"usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}}]
        )
        self.assertFalse(usage.usage_unknown)
        self.assertEqual(usage.missing_usage_calls, 0)
