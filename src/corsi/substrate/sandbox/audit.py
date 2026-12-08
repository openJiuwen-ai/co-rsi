# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Recover trusted gateway evidence independently of resource cleanup."""

import json
from pathlib import Path

from .payload import decode_files


def decode_audit(observation):
    result = observation.get("result") or {}
    encoded = result.get("audit") or observation.get("interrupted_audit")
    if encoded is None:
        if observation.get("audit_missing"):
            return None
        raise ValueError("Broker did not provide audit evidence or declare it missing")
    audit = json.loads(decode_files(encoded)["corsi-gateway-audit.json"])
    if not isinstance(audit, dict) or not isinstance(audit.get("records"), list):
        raise ValueError("Invalid gateway audit")
    if any(not isinstance(row, dict) for row in audit["records"]):
        raise ValueError("Invalid gateway audit record")
    return audit


def saved_audits(directory):
    result = []
    for path in sorted(Path(directory).glob("*.json")):
        record = json.loads(path.read_text())
        if not record.get("cleanup_confirmed") or not record.get("audit_saved"):
            raise ValueError("Sandbox cleanup or audit recovery is incomplete")
        scope = {key: record[key] for key in ("run_id", "execution_id", "audit")}
        if record.get("not_admitted") is True:
            scope["not_admitted"] = True
        result.append(scope)
    return result


def audit_records(audits):
    for scope in audits:
        if scope["audit"] is None:
            yield dict(usage=None, audit_missing=True)
        else:
            yield from scope["audit"]["records"]


def aggregate_usage(audits, *, provider, model):
    """Keep known counters on failed Target calls; missing evidence stays unknown."""
    rows = list(audit_records(audits))
    counters = (
        ("prompt_tokens", []),
        ("completion_tokens", []),
    )
    complete = True
    models = set()
    for row in rows:
        raw = row.get("usage") or {}
        if row.get("model"):
            models.add(row["model"])
        for source, values in counters:
            value = raw.get(source)
            if type(value) is int and value >= 0:
                values.append(value)
            else:
                complete = False
    (_, input_values), (_, output_values) = counters
    return dict(
        provider=provider,
        model=next(iter(models)) if len(models) == 1 else model if not models else "",
        usage=dict(
            input_tokens=sum(input_values) if input_values or not rows else None,
            output_tokens=sum(output_values) if output_values or not rows else None,
        ),
        complete=complete,
        granularity="aggregate",
        call_count=None if any(row.get("audit_missing") for row in rows) else len(rows),
    )
