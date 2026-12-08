# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Budget structured public evidence without cutting serialized JSON boundaries."""

import json


def public_task_evidence(items, inputs):
    """Project public execution facts; omit repeated transport/grading envelopes."""
    evidence = []
    for item in items:
        outputs = []
        for call in item.get("calls", []):
            if call.get("stage") != "execute":
                continue
            result = call.get("result") or call.get("failure_facts", {})
            output = result.get("output", {}) if isinstance(result, dict) else None
            if isinstance(output, dict):
                outputs.append(
                    {key: output[key] for key in ("task_prompt", "answer", "error", "trace") if key in output}
                )
        evidence.append(
            dict(
                task_id=item["task_id"],
                status=item.get("status"),
                scores=item.get("scores", {}),
                input=inputs.get(item["task_id"], {}),
                outputs=outputs,
            )
        )
    return evidence


def bounded_evidence(value, limit, marker="[truncated; full evidence retained in ahe-evidence]"):
    """Keep JSON boundaries and share space across evidence, marking omissions.

    Input order expresses priority. In particular a large rollout must not hide
    the debugger overview or every subsequent failed task.
    """

    def encode(item):
        return json.dumps(item, ensure_ascii=False)

    def fit(item, budget):
        if len(encode(item)) <= budget:
            return item
        if isinstance(item, str):
            tail = marker if budget >= len(encode(marker)) else "…"
            lo, hi = 0, len(item)
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if len(encode(item[:mid] + tail)) <= budget:
                    lo = mid
                else:
                    hi = mid - 1
            return item[:lo] + tail if len(encode(tail)) <= budget else None
        if isinstance(item, (dict, list)):
            result = {} if isinstance(item, dict) else []
            entries = list(item.items()) if isinstance(item, dict) else list(enumerate(item))
            for index, (key, child) in enumerate(entries):
                overhead = len(encode(str(key))) + 4 if isinstance(item, dict) else 2
                available = budget - len(encode(result)) - overhead
                share = available // max(1, len(entries) - index)
                reduced = fit(child, share) if share >= 4 else None
                candidate = dict(result, **{key: reduced}) if isinstance(item, dict) else [*result, reduced]
                if len(encode(candidate)) > budget:
                    break
                result = candidate
            return result
        return None

    text = encode(value)
    if len(text) <= limit:
        return text
    result = fit(dict(truncated=True, **value), limit) if isinstance(value, dict) else fit(value, limit)
    text = encode(result)
    return text if len(text) <= limit else "0" if limit < 2 else "{}"
