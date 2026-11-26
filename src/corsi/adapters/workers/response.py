# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Validate metered native Worker responses before operator-specific parsing."""

from corsi.contracts.validation import InvalidOperatorOutput


def checked_response(result, *, operation=None):
    if not isinstance(result, dict):
        raise InvalidOperatorOutput("Invalid resource Worker response")
    records = result.get("records", [])
    if not isinstance(records, list) or any(not isinstance(row, dict) for row in records):
        raise InvalidOperatorOutput("Invalid resource Worker records")
    errors = [row["error"] for row in records if row.get("error")]
    if result.get("error") or errors:
        reasons = errors or [result["error"]]
        raise InvalidOperatorOutput(
            "Resource Worker failed: " + "; ".join(map(str, reasons))[:1000]
        )
    if any(
        row.get("execution_completed") is False
        or (operation == "edit" and row.get("committed") is False)
        for row in records
    ):
        raise InvalidOperatorOutput("Resource Worker failed: incomplete execution record")
    usage = result.get("agent_usage")
    if not isinstance(usage, dict) or usage.get("complete") is not True:
        raise InvalidOperatorOutput("Resource Worker usage incomplete")
    if not isinstance(result.get("output"), str):
        raise InvalidOperatorOutput("Resource Worker did not return text")
    return result
