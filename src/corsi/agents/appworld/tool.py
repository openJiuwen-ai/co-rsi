# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""The Agent can execute code; it cannot initialize, grade or close a world."""

import json
from urllib.parse import urljoin

import httpx

TOOLS = [
    {
        "name": "appworld_execute",
        "description": "Execute Python in AppWorld. State persists across calls. Use print to inspect results.",
        "parameters": {
            "type": "object",
            "properties": {"code": {"type": "string"}},
            "required": ["code"],
            "additionalProperties": False,
        },
    }
]


async def appworld_execute(args, invocation):
    if not isinstance(args, dict) or args.keys() != {"code"} or not isinstance(args["code"], str):
        raise ValueError("Supply a Python code string")
    config = json.loads((invocation.context.working_dir / ".appworld-session.json").read_bytes())
    async with httpx.AsyncClient(timeout=config["timeout"], trust_env=False) as client:
        response = await client.post(
            urljoin(config["endpoint"], "/execute"), json=args, headers={"Authorization": "Bearer " + config["token"]}
        )
        response.raise_for_status()
        result = response.json()
    return result["output"] + ("\n[AppWorld output truncated]" if result["truncated"] else "")
