# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Discover sources and retrieve text through the task's document gateway."""

from urllib.parse import urlsplit

import httpx

TOOLS = [
    {
        "name": "web_search",
        "description": "Find links to sources for a search query.",
        "parameters": {
            "type": "object", "properties": {"query": {"type": "string"}},
            "required": ["query"], "additionalProperties": False,
        },
    },
    {
        "name": "web_fetch",
        "description": "Read the text of a web page. Long pages return the first 16000 characters.",
        "parameters": {
            "type": "object", "properties": {"url": {"type": "string"}},
            "required": ["url"], "additionalProperties": False,
        },
    },
]

TEXT_LIMIT = 16000


async def _document_service(config, name, payload):
    if not config.get("gateway"):
        raise ValueError(f"{name} requires an explicitly configured document service")
    address = config["gateway"] + "/web/" + name
    headers = {"Authorization": f"Bearer {config['api_key']}"}
    async with httpx.AsyncClient(timeout=60, trust_env=False) as client:
        response = await client.post(address, json=payload, headers=headers)
        response.raise_for_status()
        result = response.json()
    if not isinstance(result, dict) or result.get("overall_success") is not True:
        raise ValueError(f"{name} service returned no successful result")
    return result

async def web_search(args, invocation):
    query = args.get("query")
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Supply a search query")
    result = await _document_service(
        invocation.context.web, "web_search",
        {"query": query.strip(), "max_num_results": 10, "provider": "google"},
    )
    items = result.get("items")
    if not isinstance(items, list):
        raise ValueError("Search service returned invalid results")
    links = [
        f"{row.get('title', '')}\n{row['url']}"
        for row in items[:10]
        if isinstance(row, dict) and isinstance(row.get("url"), str) and row["url"]
    ]
    return "\n\n".join(links) or "No search results"


async def web_fetch(args, invocation):
    url = args.get("url")
    if set(args) != {"url"} or not isinstance(url, str):
        raise ValueError("Supply a single HTTP or HTTPS URL")
    address = urlsplit(url.strip())
    if address.scheme not in {"http", "https"} or not address.hostname or address.username is not None:
        raise ValueError("Supply a public HTTP or HTTPS URL without credentials")
    result = await _document_service(
        invocation.context.web, "web_fetch", {"url": url.strip(), "max_tokens": 100000},
    )
    document = result.get("semanticDocument")
    if not isinstance(document, str) or not document.strip():
        raise ValueError("Document service returned no text")
    if len(document) <= TEXT_LIMIT:
        return document
    marker = "\n[Page text truncated]"
    return document[:TEXT_LIMIT - len(marker)] + marker
