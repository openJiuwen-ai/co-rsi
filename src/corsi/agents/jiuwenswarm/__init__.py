# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Bundled seed for the independent JiuwenSwarm runtime."""

import shutil
from pathlib import Path

SEED = Path(__file__).with_name("seed")
SMOKE = Path(__file__).with_name("smoke")


def release_identity():
    """Identity of trusted sources, dependencies and the shipped Task runtime."""
    import hashlib
    from corsi.agents.assets import asset

    root = Path(__file__).parent
    files = [root / "runner.py", root / "container_entry.py", *sorted((root / "runtime").glob("*.py"))]
    files.extend(sorted((root / "source").glob("*.py")))
    runtime_files = {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                     for path in files}
    worker = root.parent.parent / "adapters/workers/jiuwenswarm.py"
    runtime_files["workers/jiuwenswarm.py"] = hashlib.sha256(worker.read_bytes()).hexdigest()
    return dict(
        sources=hashlib.sha256(asset("sources").read_bytes()).hexdigest(),
        dependency_lock=hashlib.sha256(asset("jiuwen-lock").read_bytes()).hexdigest(),
        platform="linux-x86_64-py312",
        runtime_files=runtime_files,
    )


def benchmark_files(profile):
    from corsi.agents.components import resource_files

    paths = set(resource_files(SEED))
    paths.add("agent.yaml")
    if profile == SKILL_PROFILE:
        paths.add("components.yaml")
        paths.update(f"skills/{path}" for path in resource_files(SMOKE / "skills"))
    return sorted(paths)


def normalize_options(config, *, base_dir=None):
    """Separate the fixed native model API from C's trusted transport policy."""
    from corsi.agents.registry import normalize_options as shared_options
    from corsi.substrate.configuration import fields, integer, text

    if not isinstance(config, dict):
        fields(config, {})
    bridge_keys = (
        "runtime_identity",
        "container_image",
        "model_only_network",
        "trusted_model_gateway",
        "upstream_stream",
        "max_calls",
        "reasoning_effort",
        "prompt_profile",
        "prompt_profile_identity",
        "allowed_tools",
    )
    bridge = {key: config[key] for key in bridge_keys if key in config}
    if any(key in config for key in ("enable_file_tools", "llm_max_retries")):
        raise ValueError("Selected harness does not expose these native model/container options")
    result = shared_options(
        {key: value for key, value in config.items() if key not in bridge}, base_dir=base_dir
    )
    if result["model_api"] != "auto":
        raise ValueError("Selected harness does not expose model_api")
    for key in ("model_only_network", "trusted_model_gateway", "upstream_stream"):
        if key in bridge and type(bridge[key]) is not bool:
            raise ValueError(key + " must be boolean")
    if "container_image" in bridge:
        text(bridge["container_image"], "container_image")
        if not bridge.get("model_only_network") or not bridge.get("trusted_model_gateway"):
            raise ValueError("Jiuwen Task image requires isolated trusted model gateway")
    elif bridge.get("model_only_network") or bridge.get("trusted_model_gateway"):
        raise ValueError("Jiuwen Task gateway requires an isolated task image")
    if "allowed_tools" in bridge:
        tools = bridge["allowed_tools"]
        if (
            not isinstance(tools, list)
            or any(not isinstance(name, str) for name in tools)
            or len(set(tools)) != len(tools)
            or not set(tools) <= {"read_file", "write_file", "list_files"}
        ):
            raise ValueError("allowed_tools must list distinct JiuwenSwarm file tools")
        required = {"qa_text_v1": set(), "qa_skill_v1": {"read_file"}}.get(
            bridge.get("prompt_profile")
        )
        if required is not None and set(tools) != required:
            raise ValueError("allowed_tools conflicts with the Jiuwen prompt profile")
    routed = bool(bridge.get("container_image") or bridge.get("upstream_stream"))
    if "max_calls" in bridge:
        integer(bridge["max_calls"], "max_calls", 1)
        if not routed:
            raise ValueError("max_calls requires a managed model gateway")
    if "reasoning_effort" in bridge:
        if bridge["reasoning_effort"] not in ("none", "minimal", "low", "medium", "high", "xhigh"):
            raise ValueError("Unsupported reasoning_effort")
        if not routed:
            raise ValueError("Jiuwen reasoning policy requires a managed model gateway")
    if "prompt_profile" in bridge and bridge["prompt_profile"] not in (
        "native",
        "qa_text_v1",
        "qa_skill_v1",
    ):
        raise ValueError("Unsupported Jiuwen Target prompt_profile")
    if bridge.get("prompt_profile") in ("qa_text_v1", "qa_skill_v1"):
        from corsi.agents.jiuwenswarm.runner import prompt_profile_identity

        expected = prompt_profile_identity(bridge["prompt_profile"])
        if "prompt_profile_identity" in bridge and bridge["prompt_profile_identity"] != expected:
            raise ValueError("Jiuwen prompt profile runtime identity changed")
        bridge["prompt_profile_identity"] = expected
    elif "prompt_profile_identity" in bridge:
        raise ValueError("Native Jiuwen profile has no text profile identity")
    if "runtime_identity" in bridge or bridge.get("container_image"):
        expected = release_identity()
        if bridge.get("runtime_identity", expected) != expected:
            raise ValueError("Frozen JiuwenSwarm runtime identity changed")
        bridge["runtime_identity"] = expected
    return dict(result, **bridge)


SKILL_PROFILE = "resources"


def resource_components(profile="text"):
    if profile not in ("text", SKILL_PROFILE):
        raise ValueError("Unknown Jiuwen resource profile")
    result = {"prompt": ["prompts/system.md"]}
    if profile == SKILL_PROFILE:
        result = {"prompt": ["prompts/**"], "skill": ["skills/**"], "config": ["agent.yaml"]}
    return result


def validate_components(declarations, profile="text"):
    from corsi.agents.components import rules

    value = rules(declarations)
    if profile == "text":
        if value != resource_components("text"):
            raise ValueError("Jiuwen text resources permit only the system instruction")
    elif profile == SKILL_PROFILE:
        if any(
            path != "agent.yaml" and not path.startswith(("prompts/", "skills/"))
            for paths in value.values()
            for path in paths
        ):
            raise ValueError("Jiuwen resource declarations require a supported native loading path")
    else:
        raise ValueError("Unknown Jiuwen resource profile")
    return value


def validate_agent(content):
    import re

    from corsi.agents.components import read_yaml
    from corsi.contracts.models import validate_relative_path

    agent = read_yaml(content)
    if (
        not isinstance(agent, dict)
        or agent.get("mode") != "agent.work.normal"
        or set(agent) - {"mode", "tools", "skills", "prompts"}
    ):
        raise ValueError("agent.yaml permits native resource selections only")
    for field in ("tools", "skills"):
        names = agent.get(field)
        if (
            not isinstance(names, list)
            or any(not isinstance(n, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", n) for n in names)
            or len(names) != len(set(names))
        ):
            raise ValueError("Native resource selections require distinct simple names")
    prompts = agent.get("prompts", {})
    if not isinstance(prompts, dict) or set(prompts) - {"system"}:
        raise ValueError("Native prompt selection permits only the system instruction")
    for path in prompts.values():
        validate_relative_path(path)
        if not path.startswith("prompts/") or "*" in path:
            raise ValueError("Native system instruction must select a file under prompts/")
    return agent


def materialize_benchmark(destination, *, profile=None):
    target = Path(shutil.copytree(SEED, destination))
    if profile is None:
        return target
    declarations = resource_components(profile)
    if profile == SKILL_PROFILE:
        import yaml

        shutil.copytree(SMOKE / "skills", target / "skills", dirs_exist_ok=True)
        skills = sorted(path.parent.name for path in (target / "skills").glob("*/SKILL.md"))
        (target / "agent.yaml").write_text(
            yaml.safe_dump(
                dict(mode="agent.work.normal", tools=["read_file"] if skills else [], skills=skills)
            ),
            encoding="utf-8",
        )
        (target / "components.yaml").write_text(yaml.safe_dump(declarations), encoding="utf-8")
    else:
        (target / "agent.yaml").write_text(
            "mode: agent.work.normal\ntools: []\nskills: []\n", encoding="utf-8"
        )
    return target


def materialize_smoke(destination):
    root = materialize_benchmark(destination)
    shutil.copytree(Path(__file__).with_name("smoke"), root, dirs_exist_ok=True)
    return root


def validate_container_resources(root, *, prompt_profile=None):
    from corsi.agents.jiuwenswarm.runner import load_agent_resources

    load_agent_resources(root, ("read_file",) if prompt_profile == "qa_skill_v1" else ())
