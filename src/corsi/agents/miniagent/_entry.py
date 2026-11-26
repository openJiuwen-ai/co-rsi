# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Isolated process protocol for a materialized CO-RSI MiniAgent harness."""

import asyncio
import json
import os
import sys
from importlib import import_module
from pathlib import Path


async def main():
    request = json.load(sys.stdin)
    with os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding="utf-8") as output:
        os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
        from openjiuwen.core.common.logging.log_config import configure_log_config

        configure_log_config({
            "backend": "default", "level": "CRITICAL", "output": ["console"],
            "interface_output": ["console"], "performance_output": ["console"],
        })
        # Load trusted helpers before placing candidate code on the import path.
        sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
        import_module("corsi.substrate.process.supervision")
        import_module("corsi.adapters.shared.request_options")
        import_module("corsi.agents.components")
        import_module("corsi.substrate.telemetry.log_redaction")
        sys.path.pop(0)
        sys.path.insert(0, request["workspace_dir"])
        from runtime.agent import run

        def send(frame):
            try:
                encoded = json.dumps(frame, ensure_ascii=False, allow_nan=False)
            except ValueError as exc:
                raise ValueError("Non-finite JSON in MiniAgent protocol") from exc
            print(encoded, file=output, flush=True)

        result = await run(**request, emit=lambda event: send({"event": event}))
        send({"result": result})


if __name__ == "__main__":
    asyncio.run(main())
