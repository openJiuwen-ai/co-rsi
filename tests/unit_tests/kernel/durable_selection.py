# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared test components for durable concurrency."""

from corsi.contracts.models import OperatorContext, VersionSummary
from corsi.contracts.validation import validate_selection
from corsi.orchestration.runtime import BoundOperator


def select_operator(complete=None, validate=None):
    return BoundOperator(
        "select",
        lambda item: (item["attempt"], [item["versions"], (), item["ctx"]], None),
        validate or (lambda value, item: validate_selection(value, item["versions"])),
        complete,
    )


def items(runtime, root, directory, count=3):
    result = []
    for slot in range(count):
        attempt = f"attempt-{slot}"
        runtime.start(attempt)
        result.append(
            dict(
                attempt=attempt,
                versions=(VersionSummary(root.snapshot_id),),
                ctx=OperatorContext(
                    call_id=attempt, config=dict(directory=str(directory), slot=slot)
                ),
            )
        )
    return result
