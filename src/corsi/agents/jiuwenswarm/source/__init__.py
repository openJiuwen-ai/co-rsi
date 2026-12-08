# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Explicit source Target for the pinned JiuwenSwarm Process CLI entry."""

from pathlib import Path

from corsi.agents.jiuwenswarm import normalize_options as normalize_fixed
from corsi.agents.jiuwenswarm import pre_rename_runtime_identity
from corsi.agents.project_source import materialize_project, project_files, snapshot_source_root
from corsi.agents.source_artifact import artifact_mounts, source_options

CORE_FILE = "sources/jiuwenswarm/jiuwenswarm/channels/process_cli/machine_entry.py"
ARTIFACT = Path("/opt/corsi-source/jiuwenswarm-runtime.tar.gz")


def load_environment(directory):
    from .build import load_environment as load

    return load(directory)


def legacy_runtime_identity():
    """Identity frozen before project editing widened the source Target’s control path."""
    current = pre_rename_runtime_identity()
    return dict(
        current,
        runtime_files=dict(
            current["runtime_files"],
            **{
                "harness/task_entry.py": "3f2814cf2d5cdaef37cf25faa850bc41393bde46043b54fd24466287cfa6ad33",
                "source/__init__.py": "232ab7009abece166f3e660cd96c8a5d393def09ff8f239e22420e5b741101be",
                "source/build.py": "3b2a8e90d639bb552f0ec93c14c8b11ed75202dce57e48c4a2cd3666435a4f13",
                "runner.py": "2ac3845e201e03bf9b89a21d7d8fa86f4713a5e61752a50e1a663c1a64acffaf",
            },
        ),
    )


def project_runtime_identity():
    """Identify Task images frozen when the full tree lived under project/."""
    current = pre_rename_runtime_identity()
    return dict(
        current,
        runtime_files=dict(
            current["runtime_files"],
            **{
                "harness/task_entry.py": "3f2814cf2d5cdaef37cf25faa850bc41393bde46043b54fd24466287cfa6ad33",
                "source/__init__.py": "c415294034267b65e940c222d5fde530dbfd0fda950880ba224de8eea1021907",
                "source/build.py": "7fec7df95138fbda93d0d28a5a080cdfde9623f81472bfaf57dc681891c32407",
                "runner.py": "63141d976a46c9833dfe051b584dcb6387c38da22b454aef327c0091af4fe2be",
            },
        ),
    )


def normalize_options(config, *, base_dir=None):
    config = dict(config)
    if "allowed_tools" in config:
        raise ValueError("JiuwenSwarm source Target keeps its fixed peripheral tool selection")

    def environment_for_image(directory):
        return dict(load_environment(directory), task_image=config.get("container_image"))

    source = source_options(config, base_dir, backend="jiuwenswarm-source", load_environment=environment_for_image)
    runtime = config.get("runtime_identity")
    legacy = runtime is not None and runtime in (legacy_runtime_identity(), project_runtime_identity())
    if legacy:
        config.pop("runtime_identity")
    result = normalize_fixed(config, base_dir=base_dir)
    if legacy:
        result["runtime_identity"] = runtime
    if not result.get("container_image"):
        raise ValueError("JiuwenSwarm source Target requires a Broker Task image")
    return dict(result, **source)


def execution_options(config):
    from corsi.adapters.shared.harness_options import native_options

    fixed = dict(config, backend="jiuwenswarm")
    result = native_options(fixed)
    for key in ("source_dir", "python_executable"):
        result.pop(key, None)
    return dict(
        result, source_environment=config["source_environment"], source_build_identity=config["source_build_identity"]
    )


def materialize_benchmark(destination, *, source_environment):
    from corsi.agents.components import backend_rules, freeze_declaration
    from corsi.agents.jiuwenswarm import materialize_benchmark as materialize_peripherals
    from corsi.agents.registry import harness

    identity = load_environment(source_environment)
    destination = materialize_peripherals(destination, profile="resources")
    from .build import baseline_files

    prefix = "sources/jiuwenswarm/"
    paths = baseline_files(source_environment, identity)
    materialize_project(
        destination,
        Path(source_environment) / "upstream" / prefix,
        "jiuwenswarm",
        (path.removeprefix(prefix) for path in paths),
    )
    freeze_declaration(destination, backend_rules(harness("jiuwenswarm-source")))
    return destination


def validate_candidate(files, config):
    from corsi.agents.jiuwenswarm.runner import validate_candidate as validate_peripherals

    project = project_files(files, "jiuwenswarm")
    source_prefix = snapshot_source_root(files, "jiuwenswarm") + "/"
    if project:
        entry = CORE_FILE.removeprefix("sources/jiuwenswarm/")
        if entry not in project:
            raise ValueError("JiuwenSwarm project has no Process CLI entry")
        peripherals = {name: state for name, state in files.items() if not name.startswith(source_prefix)}
    else:
        if CORE_FILE not in files:
            raise ValueError("JiuwenSwarm source snapshot requires its declared Process CLI entry")
        if not files[CORE_FILE].content.decode("utf-8").strip():
            raise ValueError("JiuwenSwarm Process CLI source must be nonempty UTF-8")
        peripherals = {name: state for name, state in files.items() if name != CORE_FILE}
    if set(peripherals) - {"components.yaml"}:
        from corsi.contracts.models import ScopeSpec
        from corsi.substrate.storage.scope_guard import ScopeGuard

        allowed = ScopeGuard(
            ScopeSpec(["prompts/**", "skills/**", "agent.yaml", "config/config.yaml", "components.yaml"])
        )
        if any(allowed.resolve(name) != "editable" for name in peripherals):
            raise ValueError("Unsupported JiuwenSwarm source peripheral resource")
        validate_peripherals(peripherals, config)


def task_mounts(descriptor):
    return artifact_mounts(
        descriptor, environment="CORSI_JIUWENSWARM_SOURCE_ARTIFACTS", target=ARTIFACT, label="JiuwenSwarm"
    )


def task_tools(root, prompt_profile):
    if prompt_profile == "qa_skill_v1" or (
        prompt_profile in (None, "native") and (Path(root) / "agent.yaml").is_file()
    ):
        return ("read_file",)
    return ()


def validate_container_resources(root, *, prompt_profile=None):
    from corsi.agents.jiuwenswarm.runner import load_agent_resources

    load_agent_resources(root, task_tools(root, prompt_profile))
