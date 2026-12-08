# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Stage native Worker results through the managed capability."""

from corsi.adapters.workers.workspace.staging import tree
from corsi.orchestration.worker_capability import invoke_worker
from corsi.substrate.metering.external_usage import UsageStats


def invoke(ctx, **request):
    _, receipt = invoke_worker(
        ctx, "native-agent", require_native=True, omit_files=True, require_record=False, **request
    )
    return receipt


class CapabilityWorker:
    def __init__(self, ctx):
        self.ctx = ctx
        self.records = []

    def edit(self, root, instruction, scope):
        files = tree(root)
        history_query = getattr(self.ctx, "history_query", None)
        result = invoke(
            self.ctx,
            operation="edit",
            instruction=instruction,
            files=files,
            editable=scope.editable_globs,
            **({"history_query": history_query} if history_query is not None else {}),
        )
        after = result["files"]
        if set(after) != set(files):
            raise ValueError("Agent added or deleted files")
        for name, content in after.items():
            if not isinstance(content, bytes):
                raise ValueError("Agent returned non-byte file content")
            if files[name] != content:
                if name not in scope.editable_globs:
                    raise ValueError("Agent changed an readonly file")
                (root / name).write_bytes(content)
        usage = result["agent_usage"]
        counts = usage["usage"]
        self.records.append(
            dict(
                execution_completed=True,
                committed=True,
                error=None,
                usage=UsageStats(
                    prompt_tokens=counts["input_tokens"],
                    completion_tokens=counts["output_tokens"],
                    total_tokens=sum(counts.values()),
                    llm_calls=usage["call_count"],
                ),
            )
        )
