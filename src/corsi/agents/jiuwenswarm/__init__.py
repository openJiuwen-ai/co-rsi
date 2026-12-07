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
    files = [root / "runner.py", *sorted((root / "runtime").glob("*.py"))]
    files.extend(sorted((root / "source").glob("*.py")))
    runtime_files = {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in files
    }
    from adapters import __file__ as adapters_file

    adapter_root = Path(adapters_file).parent
    worker = adapter_root / "workers/jiuwenswarm.py"
    runtime_files["workers/jiuwenswarm.py"] = hashlib.sha256(worker.read_bytes()).hexdigest()
    container_entry = adapter_root / "targets/harness/jiuwenswarm.py"
    entry_digest = hashlib.sha256(container_entry.read_bytes()).hexdigest()
    runtime_files["targets/harness/jiuwenswarm.py"] = entry_digest
    task_entry = root.parent.parent / "adapters/shared/task_entry.py"
    runtime_files["harness/task_entry.py"] = hashlib.sha256(task_entry.read_bytes()).hexdigest()
    return dict(
        sources=hashlib.sha256(asset("sources").read_bytes()).hexdigest(),
        dependency_lock=hashlib.sha256(asset("jiuwen-lock").read_bytes()).hexdigest(),
        platform="linux-x86_64-py312",
        runtime_files=runtime_files,
    )


def baseline_runtime_identity():
    """Exact release identity from e79e6b48 before moving the Task adapter."""
    return {
        "sources": "c77cde7630c1b604ddf5e3b9e90615f9a48e3175a5bf4877491a1720b8c704b6",
        "dependency_lock": "30fd3d679bbd66caa062f4baa26e756132e573b13ade44f601d17f9bc60ba60a",
        "platform": "linux-x86_64-py312",
        "runtime_files": {
            "container_entry.py": "f862cc4f3d2b5cabc68b7bbee46f179a"
            "3184bf61ffb0e70ae416f8122bf51724",
            "runner.py": "a90e7fdf439614b68b8f5136228eed355511a4aab001ff57290226d6915e70e4",
            "runtime/__init__.py": "da842ec2b6fe0c4481a0ac3e71c5894b"
            "c02512b1e61a3e64eb30ac7dccaa130d",
            "runtime/entry.py": "bafb3b56273b7e2f04e7bb61152df7c74a78db98d4d12073d665a68ba7f42bc2",
            "runtime/output.py": "498df05abd709aef833a43e1f5c1a64868eb9bb0ff9bbd1189ba0b3a433df60d",
            "runtime/profile.py": "c4955e2e7e24415769bc8e4f44ac8a6d"
            "2059bdf28501294eaded1c28ab2d8274",
            "runtime/prompt_guard.py": "1621ac8880e0e690b2a9ca1df45ef223"
            "abd34274c9b9b66d54d359f4cb0a578f",
            "runtime/skill_tools.py": "0a831dc71d8d2707aa5fb1d6c569a218"
            "cf640106740d48ca79ab16d4445c23be",
            "source/__init__.py": "a23bb3d96cd7e4d4418ef270e27c85aa"
            "4c0d1def1cff470ff27ded326a2f3100",
            "source/build.py": "3b2a8e90d639bb552f0ec93c14c8b11ed75202dce57e48c4a2cd3666435a4f13",
            "source/runner.py": "d48f80f44443318bb7ad7a36ae0be8b3c0620f1dcc842a206337a412d785b797",
            "source/task.py": "0997b9290bb49b9d9b9e1d787a5e11ee45d79b5ebab3c92df80c59b15325cfca",
            "workers/jiuwenswarm.py": "773e7db518b0a74d6f3d3e55fe73fb49"
            "5ad9e191ea9e35e54a7b8a321a4a95d2"
        }
    }


def pre_rename_runtime_identity():
    """Exact release frozen by Task images before the entry migration."""
    return {
        "sources": "c77cde7630c1b604ddf5e3b9e90615f9a48e3175a5bf4877491a1720b8c704b6",
        "dependency_lock": "30fd3d679bbd66caa062f4baa26e756132e573b13ade44f601d17f9bc60ba60a",
        "platform": "linux-x86_64-py312",
        "runtime_files": {
            "runner.py": "0942e0ada8eb8b003d513ecc80bbff507a4eed09b5d597c0e6e8d4a1107e953a",
            "runtime/__init__.py": "da842ec2b6fe0c4481a0ac3e71c5894b"
            "c02512b1e61a3e64eb30ac7dccaa130d",
            "runtime/entry.py": "bafb3b56273b7e2f04e7bb61152df7c74a78db98d4d12073d665a68ba7f42bc2",
            "runtime/output.py": "498df05abd709aef833a43e1f5c1a64868eb9bb0ff9bbd1189ba0b3a433df60d",
            "runtime/profile.py": "c4955e2e7e24415769bc8e4f44ac8a6d"
            "2059bdf28501294eaded1c28ab2d8274",
            "runtime/prompt_guard.py": "1621ac8880e0e690b2a9ca1df45ef223"
            "abd34274c9b9b66d54d359f4cb0a578f",
            "runtime/skill_tools.py": "0a831dc71d8d2707aa5fb1d6c569a218"
            "cf640106740d48ca79ab16d4445c23be",
            "source/__init__.py": "99c552902a17f11c1a5dc6777a7ac0df"
            "db07a950bb05fb3f00f533a0f98d0dd5",
            "source/build.py": "cb2b81b0c76af49d39ebd9896d576c8beaa06f3ab4202cc298b30e6803f62c6f",
            "source/task.py": "0997b9290bb49b9d9b9e1d787a5e11ee45d79b5ebab3c92df80c59b15325cfca",
            "workers/jiuwenswarm.py": "773e7db518b0a74d6f3d3e55fe73fb49"
            "5ad9e191ea9e35e54a7b8a321a4a95d2",
            "harness/task_entry.py": "f4a7a9ffcc0aec32bb94155ca45d4dec"
            "0f36994b93b2a966093ccdafa9a01495"
        }
    }


def pre_codecheck_runtime_identity():
    """Exact release frozen by JiuwenSwarm Task images at 2c526b78."""
    return {
        "sources": "c77cde7630c1b604ddf5e3b9e90615f9a48e3175a5bf4877491a1720b8c704b6",
        "dependency_lock": "30fd3d679bbd66caa062f4baa26e756132e573b13ade44f601d17f9bc60ba60a",
        "platform": "linux-x86_64-py312",
        "runtime_files": {
            "harness/task_entry.py": "c6d616adbbf2eafc90e2ce79d93c8a3d5ba1de862fac902382afea5fe323db52",
            "runner.py": "2c3e6558e34d005b06f3da90801602cd9216d3d3d1a67de58f415c104ca4bfa5",
            "runtime/__init__.py": "a5031dd7461c4321e814a2935475327faabdecbde957d786a26c2f0021e0b4ff",
            "runtime/output.py": "498df05abd709aef833a43e1f5c1a64868eb9bb0ff9bbd1189ba0b3a433df60d",
            "runtime/profile.py": "c4955e2e7e24415769bc8e4f44ac8a6d2059bdf28501294eaded1c28ab2d8274",
            "runtime/prompt_guard.py": "1621ac8880e0e690b2a9ca1df45ef223abd34274c9b9b66d54d359f4cb0a578f",
            "runtime/run_agent.py": "3f45021184b4dab4fa80cfa120d95871790120e824a1c92d7fcb725909fd98f2",
            "runtime/skill_tools.py": "0a831dc71d8d2707aa5fb1d6c569a218cf640106740d48ca79ab16d4445c23be",
            "source/__init__.py": "03887085aa26ffb0a0269aec09bb2a9644586db7c97a5e93494e1f1911de4cc7",
            "source/build.py": "fb009037d2d1a928a017af52fe7b87da07ed69c03d3b735a8256d04cc2124f95",
            "source/task.py": "0997b9290bb49b9d9b9e1d787a5e11ee45d79b5ebab3c92df80c59b15325cfca",
            "targets/harness/jiuwenswarm.py": "5e9f874eed64680a6f55f667a8623b2c93903df09e7cacb0241d05305c025f3b",
            "workers/jiuwenswarm.py": "2dc2b3d9cdb867213eeb462590d54183adb6c04139d11a206b51d59c3fb0b6af"
        }
    }



def pre_relocation_runtime_identity():
    """Exact release frozen by JiuwenSwarm Task images at 9acbe2d6."""
    identity = pre_codecheck_runtime_identity()
    identity["runtime_files"].update({
        "runner.py": "f45c58b1c13d4368df0eb3fd8e471d2fe9a1c67dd7e307edc14cf4cb60e7e80b",
        "source/build.py": "85b1343d0a46841d5de4c62831eda40da76123fdf0e96a7e527a4627e6bbfcf9",
        "targets/harness/jiuwenswarm.py": "46a59dbde245137924f2f6efa99bae119ff4d4a85128e9d1cb11046d3d2f8c87",
        "harness/task_entry.py": "ed3490683aa3c5ef019cd0ba8eb5b49e60f23a974f8b72f17de88da0648894c5",
    })
    return identity


def benchmark_files(profile):
    from corsi.agents.components import resource_files

    paths = set(resource_files(SEED))
    paths.add("agent.yaml")
    if profile == SKILL_PROFILE:
        paths.add("components.yaml")
        paths.update(f"skills/{path}" for path in resource_files(SMOKE / "skills"))
    return sorted(paths)


def execution_options(config):
    from corsi.adapters.shared.harness_options import default_execution_options

    options = default_execution_options(config)
    if "prompt_profile" in config:
        profile = options["prompt_profile"] = config["prompt_profile"]
        if profile in ("qa_text_v1", "qa_skill_v1"):
            from corsi.agents.jiuwenswarm.runner import prompt_profile_identity

            if config.get("prompt_profile_identity") != prompt_profile_identity(profile):
                raise ValueError("Jiuwen prompt profile runtime identity changed before execution")
            options["allowed_tools"] = ("read_file",) if profile == "qa_skill_v1" else ()
    return options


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
        if key in bridge and not isinstance(bridge[key], bool):
            raise ValueError(key + " must be boolean")
    if "container_image" in bridge:
        text(bridge["container_image"], "container_image")
        if not bridge.get("model_only_network") or not bridge.get("trusted_model_gateway"):
            raise ValueError("Jiuwen Task image requires isolated trusted model gateway")
    elif bridge.get("model_only_network") or bridge.get("trusted_model_gateway"):
        raise ValueError("Jiuwen Task gateway requires an isolated task image")
    if "allowed_tools" in bridge:
        tools = bridge["allowed_tools"]
        tools_error = "allowed_tools must list distinct JiuwenSwarm file tools"
        if not isinstance(tools, list) or any(not isinstance(name, str) for name in tools):
            raise ValueError(tools_error)
        unique_tools = set(tools)
        if len(unique_tools) != len(tools) or not unique_tools <= {"read_file", "write_file",
            "list_files"}:
            raise ValueError(tools_error)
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
        from corsi.agents.jiuwenswarm.source import project_runtime_identity

        identity = bridge.get("runtime_identity", expected)
        if identity not in (
            expected, pre_relocation_runtime_identity(), pre_codecheck_runtime_identity(),
            pre_rename_runtime_identity(), baseline_runtime_identity(),
            project_runtime_identity(),
        ):
            raise ValueError("Frozen JiuwenSwarm runtime identity changed")
        bridge["runtime_identity"] = identity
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
