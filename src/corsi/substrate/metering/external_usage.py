# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Validate external model usage counters."""

from collections.abc import Mapping
from dataclasses import asdict, dataclass, is_dataclass


@dataclass
class UsageStats:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    latency_ms: float = 0.0
    llm_calls: int = 0
    missing_usage_calls: int = 0
    usage_unknown: bool = False


def collect_usage(calls):
    """Retain valid counters, but never certify malformed or inconsistent usage."""
    if not isinstance(calls, (list, tuple)):
        return UsageStats(missing_usage_calls=1, usage_unknown=True)
    usage = UsageStats(llm_calls=len(calls), usage_unknown=not calls)
    fields = ("prompt_tokens", "completion_tokens", "total_tokens")
    for call in calls:
        billed = call.get("usage") if isinstance(call, Mapping) else None
        if not isinstance(billed, Mapping):
            usage.missing_usage_calls += 1
            continue
        valid = {
            key: value for key in fields if type(value := billed.get(key)) is int and value >= 0
        }
        complete = len(valid) == len(fields)
        aliases_match = all(
            source not in billed
            or (
                type(billed[source]) is int
                and billed[source] >= 0
                and billed[source] == valid.get(target)
            )
            for source, target in (
                ("input_tokens", "prompt_tokens"),
                ("output_tokens", "completion_tokens"),
            )
        )
        if (
            not complete
            or not aliases_match
            or valid["total_tokens"] != valid["prompt_tokens"] + valid["completion_tokens"]
        ):
            usage.missing_usage_calls += 1
        for key, value in valid.items():
            setattr(usage, key, getattr(usage, key) + value)
    usage.usage_unknown |= usage.missing_usage_calls > 0
    return usage


def _usage_record(value):
    if is_dataclass(value) and not isinstance(value, type):
        return asdict(value)
    return value if isinstance(value, Mapping) else {}


def usage_is_complete(value):
    """Validate a bill from these LLM-backed prototypes, including zero tokens."""
    value = _usage_record(value)
    fields = (
        "prompt_tokens",
        "completion_tokens",
        "total_tokens",
        "llm_calls",
        "missing_usage_calls",
    )
    return (
        all(type(value.get(key)) is int and value[key] >= 0 for key in fields)
        and value.get("usage_unknown") is False
        and value["missing_usage_calls"] == 0
        and value["llm_calls"] > 0
        and value["total_tokens"] == value["prompt_tokens"] + value["completion_tokens"]
    )
