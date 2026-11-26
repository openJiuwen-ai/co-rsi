# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Explicit harness wiring; optional frameworks are imported only when selected."""

from dataclasses import dataclass
from importlib import import_module

from corsi.compatibility import keyword_aliases
from corsi.substrate.configuration import fields, integer, number, text


def normalize_options(config, *, base_dir=None):
    """Shared model/limit schema; a harness may register a stricter normalizer."""
    if not isinstance(config, dict):
        fields(config, {})
    optional = {
        key: config[key]
        for key in (
            "reasoning_effort",
            "llm_max_retries",
            "container_image",
            "enable_file_tools",
            "model_only_network",
            "trusted_model_gateway",
            "upstream_stream",
            "max_calls",
        )
        if key in config
    }
    result = fields(
        {key: value for key, value in config.items() if key not in optional},
        dict(
            api_key_env="OPENAI_API_KEY",
            base_url_env="OPENAI_BASE_URL",
            model_env="MODEL_NAME",
            provider="openai-compatible",
            max_tokens=1024,
            max_turns=3,
            timeout=120,
            model_api="auto",
            failure_policy="stop",
            max_retry_tokens=None,
        ),
    )
    for key in ("api_key_env", "base_url_env", "model_env", "provider"):
        text(result[key], key)
    if any(not result[key].isidentifier() for key in ("api_key_env", "base_url_env", "model_env")):
        raise ValueError("Credential and model references must be environment variable names")
    for key in ("max_tokens", "max_turns"):
        integer(result[key], key, 1)
    number(result["timeout"], "timeout")
    if result["failure_policy"] not in ("stop", "score"):
        raise ValueError("failure_policy must be stop or score")
    if result["max_retry_tokens"] is not None:
        integer(result["max_retry_tokens"], "max_retry_tokens", result["max_tokens"])
    if result["model_api"] not in ("auto", "responses", "chat_completions"):
        raise ValueError("Unsupported model_api")
    if "reasoning_effort" in optional and optional["reasoning_effort"] not in (
        "none",
        "minimal",
        "low",
        "medium",
        "high",
        "xhigh",
    ):
        raise ValueError("Unsupported reasoning_effort")
    if "llm_max_retries" in optional:
        integer(optional["llm_max_retries"], "llm_max_retries", 1)
    if "container_image" in optional:
        text(optional["container_image"], "container_image")
    for key in (
        "enable_file_tools",
        "model_only_network",
        "trusted_model_gateway",
        "upstream_stream",
    ):
        if key in optional and type(optional[key]) is not bool:
            raise ValueError(key + " must be boolean")
    if optional.get("model_only_network") and not optional.get("container_image"):
        raise ValueError("Model-only networking requires an isolated task image")
    if optional.get("trusted_model_gateway") and (
        not optional.get("model_only_network") or result["model_api"] != "chat_completions"
    ):
        raise ValueError("Trusted gateway requires isolated model-only chat_completions")
    if optional.get("upstream_stream") and result["model_api"] != "chat_completions":
        raise ValueError("Upstream streaming requires chat_completions")
    if "max_calls" in optional:
        integer(optional["max_calls"], "max_calls", 1)
        if not optional.get("container_image") and not optional.get("upstream_stream"):
            raise ValueError("max_calls requires a managed model gateway")
    result.update(optional)
    return result


def normalize_miniagent(config, *, base_dir):
    config = dict(config)
    env_options = {}
    for key in ("web_fetch_url_env", "web_search_url_env", "web_api_key_env"):
        if key in config:
            name = config.pop(key)
            text(name, key)
            if not name.isidentifier():
                raise ValueError(f"{key} must be an environment variable name")
            env_options[key] = name
    limits = {}
    if "max_calls" in config:
        limits["max_calls"] = config.pop("max_calls")
        integer(limits["max_calls"], "max_calls", 1)
    trusted = config.pop("trusted_model_gateway", None)
    if trusted is not None and (type(trusted) is not bool or (
        trusted and config.get("container_image") and not config.get("model_only_network")
    )):
        raise ValueError("Container trusted gateway requires model-only networking")
    result = dict(normalize_options(config, base_dir=base_dir), **env_options, **limits)
    if trusted is not None:
        result["trusted_model_gateway"] = trusted
    return result


def resolve(reference):
    module, name = reference.split(":", 1)
    value = import_module(module)
    for part in name.split("."):
        value = getattr(value, part)
    return value


def component(reference, config):
    module, name = reference.split(":", 1)
    return dict(module=module, name=name, config=config)


@keyword_aliases(protected="no_access")
@dataclass(frozen=True)
class Harness:
    resources: str
    task: str
    resource_manifest: str
    worker: str | None = None
    target: str = "corsi.adapters.targets.harness.agent:AgentTarget"
    candidate_check: str | None = None
    smoke_resources: str | None = None
    task_options: tuple = ()
    task_kinds: tuple = ("text",)
    model_api: bool = True
    environment_check: str | None = None
    environment_setup: str | None = None
    resource_check: str | None = None
    no_access: tuple = ("runtime/**", "tools/**", "agent.yaml", "components.yaml")
    normalize: str = "corsi.agents.registry:normalize_options"
    resource_profiles: tuple = ("text",)
    instruction_file: str | None = None
    evolution_profiles: tuple = ()
    evolution_paths: tuple | None = None
    resource_inventory: str | None = None
    resource_target_options: tuple = ()
    environment_load: str | None = None
    container_entry: str | None = None
    container_validate: str | None = None
    wire_api: str = "chat_completions"
    broker_worker: bool = False
    artifact_mounts: str | None = None
    chat_sse_capability: str | None = None
    uses_max_turns: bool = True
    execution_options: str | None = None
    preserve_instruction: bool = False
    resource_guard: str | None = None
    resource_validator: str | None = None
    source_environment_check: str | None = None

    @property
    def external(self):
        return self.environment_check is not None


HARNESSES = {
    "miniagent": Harness(
        normalize="corsi.agents.registry:normalize_miniagent",
        container_entry="corsi.agents.miniagent._container:main",
        container_validate="corsi.agents.miniagent:validate_container_resources",
        instruction_file="prompts/system.md",
        resource_inventory="corsi.agents.miniagent:benchmark_files",
        resources="corsi.agents.miniagent:materialize_benchmark",
        task="corsi.agents.miniagent.runner:MiniAgentAdapter",
        resource_manifest="miniagent/resources.yaml",
        candidate_check="corsi.agents.miniagent.runner:validate_candidate",
        resource_validator="corsi.agents.components:validate_agent",
        worker="corsi.adapters.workers.miniagent:MiniAgentWorker",
        broker_worker=True,
        resource_profiles=("text", "benchmark-initial", "benchmark-evolution"),
        evolution_profiles=("benchmark-evolution",),
        resource_check="corsi.agents.miniagent:check_resources",
    ),
    "codex": Harness(
        resources="corsi.agents.codex:materialize_benchmark",
        resource_manifest="codex/resources.yaml",
        resource_inventory="corsi.agents.codex:benchmark_files",
        task="corsi.agents.codex.runner:CodexAdapter",
        worker="corsi.adapters.workers.codex:CodexWorker",
        candidate_check="corsi.agents.codex.runner:validate_candidate",
        normalize="corsi.agents.codex:normalize_options",
        execution_options="corsi.agents.codex:execution_options",
        container_entry="corsi.agents.codex.container_entry:run_pinned_task",
        container_validate="corsi.agents.codex:validate_resources",
        wire_api="responses",
        broker_worker=True,
        instruction_file="AGENTS.md",
        preserve_instruction=True,
        resource_guard="library.operators.filter.codex:CodexGuard",
        no_access=("components.yaml",),
        evolution_profiles=("text",),
        resource_check="corsi.agents.codex:check_resources",
    ),
    "dsh": Harness(
        resources="corsi.agents.dsh:materialize_benchmark",
        resource_manifest="dsh/resources.yaml",
        resource_inventory="corsi.agents.dsh:benchmark_files",
        task="corsi.agents.dsh.runner:DshAdapter",
        worker="corsi.adapters.workers.dsh:DshWorker",
        candidate_check="corsi.agents.dsh:validate_candidate",
        normalize="corsi.agents.dsh:normalize_options",
        execution_options="corsi.agents.dsh:execution_options",
        container_entry="corsi.agents.dsh.container_entry:run_pinned_task",
        container_validate="corsi.agents.dsh:validate_resources",
        wire_api="messages",
        broker_worker=True,
        instruction_file="AGENTS.md",
        preserve_instruction=True,
        no_access=("components.yaml",),
        evolution_profiles=("text",),
    ),
    "claude": Harness(
        resources="corsi.agents.claude:materialize_benchmark",
        resource_manifest="claude/resources.yaml",
        resource_inventory="corsi.agents.claude:benchmark_files",
        task="corsi.agents.claude.runner:ClaudeAdapter",
        worker="corsi.adapters.workers.claude:ClaudeWorker",
        candidate_check="corsi.agents.claude:validate_candidate",
        normalize="corsi.agents.claude:normalize_options",
        execution_options="corsi.agents.claude:execution_options",
        container_entry="corsi.agents.claude.container_entry:run_pinned_task",
        container_validate="corsi.agents.claude:validate_resources",
        wire_api="messages",
        broker_worker=True,
        instruction_file="AGENTS.md",
        preserve_instruction=True,
        no_access=("components.yaml",),
        evolution_profiles=("text",),
        resource_check="corsi.agents.claude:check_resources",
    ),
    "dsh-source": Harness(
        resources="corsi.agents.dsh.source:materialize_benchmark",
        resource_manifest="dsh/source/resources.yaml",
        task="corsi.agents.dsh.source.runner:DshSourceAdapter",
        candidate_check="corsi.agents.dsh.source:validate_candidate",
        normalize="corsi.agents.dsh.source:normalize_options",
        execution_options="corsi.agents.dsh.source:execution_options",
        environment_setup="corsi.agents.dsh.source.build:setup_environment",
        container_entry="corsi.agents.dsh.source:run_source_task",
        container_validate="corsi.agents.dsh:validate_resources",
        artifact_mounts="corsi.agents.dsh.source:task_mounts",
        resource_target_options=("source_environment",),
        wire_api="messages",
        preserve_instruction=True,
        no_access=("components.yaml",),
        evolution_profiles=("text",),
    ),
    "pi": Harness(
        resources="corsi.agents.pi:materialize_benchmark",
        resource_manifest="pi/resources.yaml",
        resource_inventory="corsi.agents.pi:benchmark_files",
        task="corsi.agents.pi.runner:PiAdapter",
        worker="corsi.adapters.workers.pi:PiWorker",
        candidate_check="corsi.agents.pi:validate_candidate",
        normalize="corsi.agents.pi:normalize_options",
        execution_options="corsi.agents.pi:execution_options",
        container_entry="corsi.agents.pi.container_entry:run_pinned_task",
        container_validate="corsi.agents.pi:validate_resources",
        chat_sse_capability="pi_chat_sse",
        uses_max_turns=False,
        broker_worker=True,
        instruction_file="AGENTS.md",
        preserve_instruction=True,
        no_access=("components.yaml",),
        evolution_profiles=("text",),
    ),
    "pi-source": Harness(
        resources="corsi.agents.pi.source:materialize_benchmark",
        resource_manifest="pi/source/resources.yaml",
        task="corsi.agents.pi.source.runner:PiSourceAdapter",
        candidate_check="corsi.agents.pi.source:validate_candidate",
        normalize="corsi.agents.pi.source:normalize_options",
        execution_options="corsi.agents.pi.source:execution_options",
        environment_setup="corsi.agents.pi.source.build:setup_environment",
        container_entry="corsi.agents.pi.source:run_source_task",
        container_validate="corsi.agents.pi:validate_resources",
        artifact_mounts="corsi.agents.pi.source:task_mounts",
        resource_target_options=("source_environment",),
        chat_sse_capability="pi_chat_sse",
        uses_max_turns=False,
        preserve_instruction=True,
        no_access=("components.yaml",),
        evolution_profiles=("text",),
    ),
    "jiuwenswarm": Harness(
        chat_sse_capability="jiuwenswarm_sse",
        container_entry="corsi.agents.jiuwenswarm.container_entry:main",
        container_validate="corsi.agents.jiuwenswarm:validate_container_resources",
        instruction_file="prompts/system.md",
        evolution_paths=("prompts/system.md",),
        resource_profiles=("text", "resources"),
        evolution_profiles=("text", "resources"),
        normalize="corsi.agents.jiuwenswarm:normalize_options",
        resources="corsi.agents.jiuwenswarm:materialize_benchmark",
        task="corsi.agents.jiuwenswarm.runner:JiuwenSwarmAdapter",
        resource_manifest="jiuwenswarm/resources.yaml",
        resource_inventory="corsi.agents.jiuwenswarm:benchmark_files",
        candidate_check="corsi.agents.jiuwenswarm.runner:validate_candidate",
        resource_validator="corsi.agents.jiuwenswarm:validate_agent",
        smoke_resources="corsi.agents.jiuwenswarm:materialize_smoke",
        task_options=("allowed_tools",),
        worker="corsi.adapters.workers.jiuwenswarm:JiuwenSwarmBrokerWorker",
        broker_worker=True,
        model_api=False,
        environment_check="corsi.agents.jiuwenswarm.environment:check_environment",
        environment_setup="corsi.agents.jiuwenswarm.environment:setup_environment",
        environment_load="corsi.agents.jiuwenswarm.environment:load_environment",
        no_access=("config/**", "components.yaml"),
    ),
    "jiuwenswarm-source": Harness(
        resources="corsi.agents.jiuwenswarm.source:materialize_benchmark",
        task="corsi.agents.jiuwenswarm.source.runner:JiuwenSwarmSourceAdapter",
        resource_manifest="jiuwenswarm/source/resources.yaml",
        normalize="corsi.agents.jiuwenswarm.source:normalize_options",
        execution_options="corsi.agents.jiuwenswarm.source:execution_options",
        candidate_check="corsi.agents.jiuwenswarm.source:validate_candidate",
        environment_setup="corsi.agents.jiuwenswarm.source.build:setup_environment",
        source_environment_check="corsi.agents.jiuwenswarm.source:load_environment",
        container_entry="corsi.agents.jiuwenswarm.source:run_source_task",
        container_validate="corsi.agents.jiuwenswarm:validate_container_resources",
        artifact_mounts="corsi.agents.jiuwenswarm.source:task_mounts",
        chat_sse_capability="jiuwenswarm_sse",
        resource_target_options=("source_environment",),
        preserve_instruction=True,
        model_api=False,
        no_access=("components.yaml",),
        evolution_profiles=("text",),
    ),
    "codex-source": Harness(
        resources="corsi.agents.codex.source:materialize_benchmark",
        resource_manifest="codex/source/resources.yaml",
        task="corsi.agents.codex.source.runner:CodexSourceAdapter",
        candidate_check="corsi.agents.codex.source:validate_candidate",
        normalize="corsi.agents.codex.source:normalize_options",
        execution_options="corsi.agents.codex.source:execution_options",
        environment_setup="corsi.agents.codex.source.build:setup_environment",
        container_entry="corsi.agents.codex.container_entry:run_source_task",
        artifact_mounts="corsi.agents.codex.source.transport:task_mounts",
        container_validate="corsi.agents.codex:validate_resources",
        resource_target_options=("source_environment",),
        wire_api="responses",
        preserve_instruction=True,
        no_access=("components.yaml",),
        evolution_profiles=("text",),
    ),
}


CLOSED_SOURCE_HARNESSES = ("claude-source",)


def harness(name):
    if name in CLOSED_SOURCE_HARNESSES:
        from corsi.agents.claude import SOURCE_UNAVAILABLE

        raise ValueError(SOURCE_UNAVAILABLE)
    try:
        return HARNESSES[name]
    except (KeyError, TypeError):
        raise ValueError(f"Unknown harness: {name}") from None


def load_managed_environment(backend, directory):
    """Read a selected backend's runtime paths without starting its interpreter."""
    selected = harness(backend)
    if selected.environment_load is None:
        raise ValueError(f"Harness {backend} does not provide managed environment metadata")
    metadata = resolve(selected.environment_load)(directory)
    if metadata.get("backend") != backend:
        raise ValueError("Backend differs from managed environment")
    return metadata


def normalize_resource_validator(reference=None, *, legacy_backend=None):
    """Interpret a frozen validator reference or a predecessor backend key."""
    if reference is not None and legacy_backend is not None:
        raise ValueError("Conflicting resource validator and resource backend")
    if reference is None:
        reference = harness(legacy_backend or "miniagent").resource_validator
    if not isinstance(reference, str) or not any(
        item.resource_validator == reference for item in HARNESSES.values()
    ):
        raise ValueError("Unknown Harness resource validator")
    return reference


def resource_validator(reference=None):
    return resolve(normalize_resource_validator(reference))
