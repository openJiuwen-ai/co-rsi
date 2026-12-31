# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Pure stdlib test builder for CO-RSI archive fixtures (no pytest dependency)."""

import hashlib
import json


class RecordBuilder:
    def __init__(self, directory):
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)
        self.sequence = 0

    def fact(self, kind, **fields):
        self.sequence += 1
        event = dict(
            run_id="experiment",
            record_id=f"record-{self.sequence}",
            kind=kind,
            occurred_at=f"2026-11-17T10:00:{self.sequence % 60:02d}+00:00",
            **fields,
        )
        with (self.directory / "archive.jsonl").open("a") as handle:
            handle.write(json.dumps(dict(sequence=self.sequence, event=event)) + "\n")
        return event

    def reference(self, value, path=None):
        data = json.dumps(value).encode()
        path = path or f"runtime/{hashlib.sha256(data).hexdigest()}.json"
        target = self.directory / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return dict(path=path, sha256=hashlib.sha256(data).hexdigest())

    def runtime(self, key, value):
        return self.fact("runtime_recorded", metadata=dict(key=key), artifacts=[self.reference(value)])

    def observe(self, identity, kind, **fields):
        target = self.directory / "observability/events-00000000.jsonl"
        target.parent.mkdir(exist_ok=True)
        with target.open("a") as handle:
            handle.write(
                json.dumps(
                    dict(
                        run_id="experiment",
                        record_id=identity,
                        kind=kind,
                        occurred_at="2026-11-17T11:00:00+00:00",
                        **fields,
                    )
                )
                + "\n"
            )

    def call(self, name, terminal=False):
        self.runtime(f"call:{name}:identity", dict(stage="diagnose", role="diagnose"))
        self.runtime(f"call:{name}:attempt", dict(attempt_id="attempt-1"))
        self.runtime(f"{name}:start:0", dict(execution_id=f"worker-{name}", started_at=1))
        if terminal:
            self.runtime(f"call:{name}:terminal", dict(status="completed", value="A result"))
            self.fact(
                "call_result",
                call_id=name,
                attempt_id="attempt-1",
                status="completed",
                metadata=dict(stage="diagnose"),
            )
