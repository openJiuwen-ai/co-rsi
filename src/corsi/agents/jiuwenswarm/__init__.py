# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Bundled seed for the independent JiuwenSwarm runtime."""

import shutil
from pathlib import Path

SEED = Path(__file__).with_name("seed")
SMOKE = Path(__file__).with_name("smoke")
SKILL_PROFILE = "resources"
SWEBENCH_RESOURCE_PROFILE = "swebench_resources"


def validate_experiment_profile(profile, task_kind, target):
    """Validate the resource profile against the fixed Target's execution mode."""
    prompt_profile = target.get("prompt_profile")
    if profile == SWEBENCH_RESOURCE_PROFILE:
        if (
            task_kind != "repository_patch"
            or prompt_profile not in (None, "native")
            or not target.get("container_image")
        ):
            raise ValueError("SWE-bench resources require a native container repository patch Target")
    if (profile == SKILL_PROFILE) != (prompt_profile == "qa_skill_v1"):
        raise ValueError("Jiuwen native Skill resources and qa_skill_v1 must be selected together")


def _seed_skills(profile):
    if profile == SKILL_PROFILE:
        return SMOKE / "skills"
    if profile == SWEBENCH_RESOURCE_PROFILE:
        return Path(__file__).with_name("swebench") / "skills"
    return None


def release_identity():
    """Identity of trusted sources, dependencies and the shipped Task runtime."""
    import hashlib

    from corsi.agents.assets import asset

    return dict(
        sources=hashlib.sha256(asset("sources").read_bytes()).hexdigest(),
        dependency_lock=hashlib.sha256(asset("jiuwen-lock").read_bytes()).hexdigest(),
        platform="linux-x86_64-py312",
        runtime_version="2",
    )


def pre_workspace_runtime_identity():
    """Exact versioned release of the upstream Task images at 067ad9d."""
    return dict(
        sources="c77cde7630c1b604ddf5e3b9e90615f9a48e3175a5bf4877491a1720b8c704b6",
        dependency_lock="30fd3d679bbd66caa062f4baa26e756132e573b13ade44f601d17f9bc60ba60a",
        platform="linux-x86_64-py312",
        runtime_version="1",
    )


def baseline_runtime_identity():
    """Exact release identity from e79e6b48 before moving the Task adapter."""
    return {
        "sources": "c77cde7630c1b604ddf5e3b9e90615f9a48e3175a5bf4877491a1720b8c704b6",
        "dependency_lock": "30fd3d679bbd66caa062f4baa26e756132e573b13ade44f601d17f9bc60ba60a",
        "platform": "linux-x86_64-py312",
        "runtime_files": {
            "container_entry.py": "f862cc4f3d2b5cabc68b7bbee46f179a3184bf61ffb0e70ae416f8122bf51724",
            "runner.py": "a90e7fdf439614b68b8f5136228eed355511a4aab001ff57290226d6915e70e4",
            "runtime/__init__.py": "da842ec2b6fe0c4481a0ac3e71c5894bc02512b1e61a3e64eb30ac7dccaa130d",
            "runtime/entry.py": "bafb3b56273b7e2f04e7bb61152df7c74a78db98d4d12073d665a68ba7f42bc2",
            "runtime/output.py": "498df05abd709aef833a43e1f5c1a64868eb9bb0ff9bbd1189ba0b3a433df60d",
            "runtime/profile.py": "c4955e2e7e24415769bc8e4f44ac8a6d2059bdf28501294eaded1c28ab2d8274",
            "runtime/prompt_guard.py": "1621ac8880e0e690b2a9ca1df45ef223abd34274c9b9b66d54d359f4cb0a578f",
            "runtime/skill_tools.py": "0a831dc71d8d2707aa5fb1d6c569a218cf640106740d48ca79ab16d4445c23be",
            "source/__init__.py": "a23bb3d96cd7e4d4418ef270e27c85aa4c0d1def1cff470ff27ded326a2f3100",
            "source/build.py": "3b2a8e90d639bb552f0ec93c14c8b11ed75202dce57e48c4a2cd3666435a4f13",
            "source/runner.py": "d48f80f44443318bb7ad7a36ae0be8b3c0620f1dcc842a206337a412d785b797",
            "source/task.py": "0997b9290bb49b9d9b9e1d787a5e11ee45d79b5ebab3c92df80c59b15325cfca",
            "workers/jiuwenswarm.py": "773e7db518b0a74d6f3d3e55fe73fb495ad9e191ea9e35e54a7b8a321a4a95d2",
        },
    }


def pre_rename_runtime_identity():
    """Exact release frozen by Task images before the entry migration."""
    return {
        "sources": "c77cde7630c1b604ddf5e3b9e90615f9a48e3175a5bf4877491a1720b8c704b6",
        "dependency_lock": "30fd3d679bbd66caa062f4baa26e756132e573b13ade44f601d17f9bc60ba60a",
        "platform": "linux-x86_64-py312",
        "runtime_files": {
            "runner.py": "0942e0ada8eb8b003d513ecc80bbff507a4eed09b5d597c0e6e8d4a1107e953a",
            "runtime/__init__.py": "da842ec2b6fe0c4481a0ac3e71c5894bc02512b1e61a3e64eb30ac7dccaa130d",
            "runtime/entry.py": "bafb3b56273b7e2f04e7bb61152df7c74a78db98d4d12073d665a68ba7f42bc2",
            "runtime/output.py": "498df05abd709aef833a43e1f5c1a64868eb9bb0ff9bbd1189ba0b3a433df60d",
            "runtime/profile.py": "c4955e2e7e24415769bc8e4f44ac8a6d2059bdf28501294eaded1c28ab2d8274",
            "runtime/prompt_guard.py": "1621ac8880e0e690b2a9ca1df45ef223abd34274c9b9b66d54d359f4cb0a578f",
            "runtime/skill_tools.py": "0a831dc71d8d2707aa5fb1d6c569a218cf640106740d48ca79ab16d4445c23be",
            "source/__init__.py": "99c552902a17f11c1a5dc6777a7ac0dfdb07a950bb05fb3f00f533a0f98d0dd5",
            "source/build.py": "cb2b81b0c76af49d39ebd9896d576c8beaa06f3ab4202cc298b30e6803f62c6f",
            "source/task.py": "0997b9290bb49b9d9b9e1d787a5e11ee45d79b5ebab3c92df80c59b15325cfca",
            "workers/jiuwenswarm.py": "773e7db518b0a74d6f3d3e55fe73fb495ad9e191ea9e35e54a7b8a321a4a95d2",
            "harness/task_entry.py": "f4a7a9ffcc0aec32bb94155ca45d4dec0f36994b93b2a966093ccdafa9a01495",
        },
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
            "workers/jiuwenswarm.py": "2dc2b3d9cdb867213eeb462590d54183adb6c04139d11a206b51d59c3fb0b6af",
        },
    }


def pre_relocation_runtime_identity():
    """Exact release frozen by JiuwenSwarm Task images at 9acbe2d6."""
    identity = pre_codecheck_runtime_identity()
    identity["runtime_files"].update(
        {
            "runner.py": "f45c58b1c13d4368df0eb3fd8e471d2fe9a1c67dd7e307edc14cf4cb60e7e80b",
            "source/build.py": "85b1343d0a46841d5de4c62831eda40da76123fdf0e96a7e527a4627e6bbfcf9",
            "targets/harness/jiuwenswarm.py": "46a59dbde245137924f2f6efa99bae119ff4d4a85128e9d1cb11046d3d2f8c87",
            "harness/task_entry.py": "ed3490683aa3c5ef019cd0ba8eb5b49e60f23a974f8b72f17de88da0648894c5",
        }
    )
    return identity


def pre_ruff_runtime_identity():
    """Exact Task release before formatting the bundled JiuwenSwarm sources."""
    identity = pre_relocation_runtime_identity()
    identity["runtime_files"].update(
        {
            "runner.py": "26a6a0b1c882f97f381a6aa446f3ff0a091c96307886c41bb42b65b32740581d",
            "source/__init__.py": "20b298c675b8f480c84e6cbb8e8baead942053c6df3931a3dc28c220978963c9",
            "source/build.py": "03171d87e573eaa7a9bbb3da37c14c9861919763ab67f600a6bba5c37c39e71f",
            "workers/jiuwenswarm.py": "50f77a5b004ec84615e31c7f4a9db876b296823153d1e78e147f790fd200cc00",
            "targets/harness/jiuwenswarm.py": "42c8ca0e972dc0d88570fdc62988377f556162c5e9a8da1a0bd6632bf7c81abe",
        }
    )
    return identity


def pre_repository_patch_runtime_identity():
    """Exact release frozen by JiuwenSwarm Task images at ab383f6."""
    identity = pre_relocation_runtime_identity()
    identity["runtime_files"].update(
        {
            "runner.py": "2691eff2ee604bd4f7be4be3d57db560b5aaee0669e5311c7efec771985eff68",
            "runtime/output.py": "aae4bec667d0ea395edf79695072e2feba9f8542c8e30e8d69bbbaf9bc898a4d",
            "runtime/run_agent.py": "45516014ca91215e3d0a7901ac03caa7f1a223c8aeba626ee8e52d6a62c1556c",
            "source/__init__.py": "735950431ed3906eaa4d5e1a318f4f4d1b39872401a3e84fb66c06622616cecf",
            "source/build.py": "6b24fdce3814fbb741c68d0b8359cda0f3ed6f39909692d4c4a00d43a3dcfa3e",
            "source/task.py": "0476fc5e96a4088417085c4b2271adb58569cf1f257d45647f394c57e6f00ab3",
            "targets/harness/jiuwenswarm.py": "5b5f92e84e27b55e95774ad7723f21b9ddf19872e73945766188efe322964bbc",
            "workers/jiuwenswarm.py": "50f77a5b004ec84615e31c7f4a9db876b296823153d1e78e147f790fd200cc00",
        }
    )
    return identity


def previous_workspace_runtime_identity():
    """Exact hashed workspace release frozen by the JiuwenSwarm images at 2068d4e."""
    identity = pre_repository_patch_runtime_identity()
    identity["runtime_files"].update(
        {
            "agents/source_artifact.py": "65de60df0a15705799608b680479c0795a16961ea31e6c15336b9320a0b0dcc0",
            "contracts/benchmark.py": "c10d4d708fd42461c1155b3fd7fdafc373eac150e5235fc55a8ae7fc69523d09",
            "runner.py": "076fc7ff61dccb6723a74303cae37c250ff14d73ca078255c020ff9ee3dee45a",
            "source/__init__.py": "7a3f9c24d7db54cb41459ed870928b882a8ae156990ba9a895c81cf62c1ee86a",
            "source/build.py": "41ae3f08c21b0d8c64985faaece5df99c6d0e2bf828b99b114cc647cd3639667",
            "substrate/sandbox/git_workspace.py": "df8921aac96374108b1619a27c3a6b80af8e7ee9e97bc05485f0e9a9d208162f",
            "substrate/sandbox/task_workspace.py": "21d70148324ba90acaf354c585c8a7a27cfab64144a0a4b902148934d65af3be",
            "targets/harness/jiuwenswarm.py": "15c18925e6d054274ee33eb562e8600f82c11aa0c9ed46dc0b7e48402810bb03",
        }
    )
    return identity


def workspace_smoke_runtime_identity():
    """Exact hashed release frozen in the five Git workspace smoke recipes."""
    identity = previous_workspace_runtime_identity()
    identity["runtime_files"].update(
        {
            "substrate/sandbox/git_workspace.py": "563aaafcbac974e686b479a6eb1011b21b9c45ad9365a56d5b16d9d4b5b42ae7",
            "substrate/sandbox/task_workspace.py": "3992f41d104b1a3c7dcde6521b1bdfdfb5f11846749f1a66551f6cb1bea506c6",
        }
    )
    return identity


def archived_runtime_identities():
    """Runtime receipts a controller can send unchanged to historical images."""
    from .source import project_runtime_identity

    releases = (
        pre_workspace_runtime_identity,
        previous_workspace_runtime_identity,
        workspace_smoke_runtime_identity,
        pre_repository_patch_runtime_identity,
        pre_ruff_runtime_identity,
        pre_relocation_runtime_identity,
        pre_codecheck_runtime_identity,
        pre_rename_runtime_identity,
        baseline_runtime_identity,
        project_runtime_identity,
    )
    return tuple(release() for release in releases)


def benchmark_files(profile):
    from corsi.agents.components import resource_files

    paths = set(resource_files(SEED))
    paths.add("agent.yaml")
    skills = _seed_skills(profile)
    if skills is not None:
        paths.add("components.yaml")
        paths.update(f"skills/{path}" for path in resource_files(skills))
    return sorted(paths)


def _validate_prompt_profile_identity(profile, identity, *, runtime_identity, container_image):
    from .runner import prompt_profile_identity
    from .runtime.profile import profile_file_names

    if identity == prompt_profile_identity(profile):
        return
    # A versioned Task uses the new profile format. Hashed archival releases
    # and historical host configurations used the original profile receipt.
    versioned_task = isinstance(runtime_identity, dict) and "runtime_version" in runtime_identity
    if profile in ("qa_text_v1", "qa_skill_v1") and not (container_image and versioned_task):
        files = pre_ruff_runtime_identity()["runtime_files"]
        archived = dict(
            profile=profile,
            profile_version="1",
            runtime_files={name: files[f"runtime/{name}"] for name in profile_file_names(profile)},
        )
        if identity == archived:
            return
    raise ValueError("Jiuwen prompt profile runtime identity changed")


def execution_options(config):
    from corsi.adapters.shared.harness_options import default_execution_options

    options = default_execution_options(config)
    if "prompt_profile" in config:
        profile = options["prompt_profile"] = config["prompt_profile"]
        if profile in ("qa_text_v1", "qa_skill_v1"):
            identity = config.get("prompt_profile_identity")
            _validate_prompt_profile_identity(
                profile,
                identity,
                runtime_identity=config.get("runtime_identity"),
                container_image=config.get("container_image"),
            )
            options["frozen_prompt_profile_identity"] = identity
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
    result = shared_options({key: value for key, value in config.items() if key not in bridge}, base_dir=base_dir)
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
        if len(unique_tools) != len(tools) or not unique_tools <= {"read_file", "write_file", "list_files"}:
            raise ValueError(tools_error)
        required = {"qa_text_v1": set(), "qa_skill_v1": {"read_file"}}.get(bridge.get("prompt_profile"))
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

        profile = bridge["prompt_profile"]
        identity = bridge.get("prompt_profile_identity", prompt_profile_identity(profile))
        _validate_prompt_profile_identity(
            profile,
            identity,
            runtime_identity=bridge.get("runtime_identity"),
            container_image=bridge.get("container_image"),
        )
        bridge["prompt_profile_identity"] = identity
    elif "prompt_profile_identity" in bridge:
        raise ValueError("Native Jiuwen profile has no text profile identity")
    if "runtime_identity" in bridge or bridge.get("container_image"):
        expected = release_identity()
        identity = bridge.get("runtime_identity", expected)
        if identity != expected and identity not in archived_runtime_identities():
            raise ValueError("Frozen JiuwenSwarm runtime identity changed")
        bridge["runtime_identity"] = identity
    return dict(result, **bridge)


def resource_components(profile="text"):
    if profile == "text":
        return {"prompt": ["prompts/system.md"]}
    if profile == SKILL_PROFILE:
        return {"prompt": ["prompts/**"], "skill": ["skills/**"], "config": ["agent.yaml"]}
    if profile == SWEBENCH_RESOURCE_PROFILE:
        return {"prompt": ["prompts/system.md"], "skill": ["skills/*/SKILL.md"]}
    raise ValueError("Unknown Jiuwen resource profile")


def validate_components(declarations, profile="text"):
    from corsi.agents.components import rules

    value = rules(declarations)
    if profile == "text":
        if value != resource_components("text"):
            raise ValueError("Jiuwen text resources permit only the system instruction")
    elif profile == SWEBENCH_RESOURCE_PROFILE:
        if (
            any(path != "prompts/system.md" for path in value.get("prompt", ()))
            or any(
                not path.startswith("skills/") or path.count("/") != 2 or not path.endswith("/SKILL.md") or "**" in path
                for path in value.get("skill", ())
            )
            or set(value) - {"prompt", "skill"}
        ):
            raise ValueError("SWE-bench resources permit the system instruction and skill documents")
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
    seed_skills = _seed_skills(profile)
    if seed_skills is not None:
        import yaml

        shutil.copytree(seed_skills, target / "skills", dirs_exist_ok=True)
        skills = sorted(path.parent.name for path in (target / "skills").glob("*/SKILL.md"))
        (target / "agent.yaml").write_text(
            yaml.safe_dump(dict(mode="agent.work.normal", tools=["read_file"] if skills else [], skills=skills)),
            encoding="utf-8",
        )
        (target / "components.yaml").write_text(yaml.safe_dump(declarations), encoding="utf-8")
    else:
        (target / "agent.yaml").write_text("mode: agent.work.normal\ntools: []\nskills: []\n", encoding="utf-8")
    return target


def materialize_smoke(destination):
    root = materialize_benchmark(destination)
    shutil.copytree(Path(__file__).with_name("smoke"), root, dirs_exist_ok=True)
    return root


def validate_container_resources(root, *, prompt_profile=None, allowed_tools=None):
    from corsi.agents.jiuwenswarm.runner import load_agent_resources

    if allowed_tools is None:
        allowed_tools = ("read_file",) if prompt_profile == "qa_skill_v1" else ()
    load_agent_resources(root, allowed_tools)
