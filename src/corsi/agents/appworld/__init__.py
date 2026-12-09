# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""LiteAgent resources with a fixed interactive AppWorld tool."""

import sys
from pathlib import Path

import yaml

from corsi.agents.liteagent import materialize_benchmark as liteagent_resources
from corsi.agents.registry import normalize_liteagent
from corsi.substrate.configuration import integer, text


def normalize(config, *, base_dir):
    config = dict(config)
    options = dict(
        appworld_python=sys.executable,
        max_interactions=1000,
        max_api_calls_per_interaction=1000,
        code_timeout=60,
        tool_output_chars=32000,
    )
    for name, default in list(options.items()):
        options[name] = config.pop(name, default)
    python = text(options["appworld_python"], "appworld_python")
    options["appworld_python"] = str(Path(base_dir or Path.cwd()) / python)
    for name in ("max_interactions", "max_api_calls_per_interaction", "tool_output_chars"):
        integer(options[name], name, 1)
    integer(options["code_timeout"], "code_timeout", 1)
    forbidden = ("container_image", "enable_file_tools", "model_only_network")
    if any(config.get(key) for key in forbidden):
        raise ValueError("AppWorld currently requires host execution with file tools disabled")
    return dict(normalize_liteagent(config, base_dir=base_dir), **options)


def execution_options(config):
    required = (
        "max_turns",
        "timeout",
        "appworld_python",
        "max_interactions",
        "max_api_calls_per_interaction",
        "code_timeout",
        "tool_output_chars",
    )
    options = {key: config[key] for key in required}
    for key in ("max_calls", "upstream_stream"):
        if key in config:
            options[key] = config[key]
    return options


def materialize_benchmark(destination, *, profile="text"):
    if profile != "text":
        raise ValueError("AppWorld supports the text resource profile")
    root = liteagent_resources(destination, profile="text")
    source = Path(__file__).with_name("tool.py")
    (root / "tools" / "appworld.py").write_bytes(source.read_bytes())
    (root / "agent.yaml").write_text(
        yaml.safe_dump(
            dict(
                prompts=dict(system="prompts/system.md"),
                tools=["appworld_execute"],
                skills=[],
                rails=[],
                sub_agents=[],
            )
        ),
        encoding="utf-8",
    )
    return root
