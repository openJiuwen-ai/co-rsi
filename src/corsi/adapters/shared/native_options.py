# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Options shared by native Harness Targets and Workers."""

import os
from pathlib import Path

from corsi.agents.registry import harness, resolve
from corsi.substrate.configuration import text


def normalize_native(config, base_dir):
    if not isinstance(config, dict):
        raise ValueError("Harness configuration must be a mapping")
    backend = config.get("backend", "miniagent")
    selected = harness(backend)
    worker_execution = config.get("worker_execution")
    if worker_execution is not None and (
        backend != "jiuwenswarm" or worker_execution not in ("broker", "process")
    ):
        raise ValueError("worker_execution requires JiuwenSwarm broker or process")
    paths = ("source_dir", "python_executable", "environment")
    if backend == "jiuwenswarm" and worker_execution == "broker" and any(config.get(key) is not None for key in paths):
        raise ValueError("JiuwenSwarm Broker Worker uses its Task image, not host backend paths")
    result = resolve(selected.normalize)(
        {key: value for key, value in config.items() if key not in ("backend", "worker_execution", *paths)},
        base_dir=base_dir,
    )
    result.update(backend=backend, **{key: config.get(key) for key in paths})
    if worker_execution is not None:
        if worker_execution == "broker" and not result.get("container_image"):
            raise ValueError("JiuwenSwarm Broker Worker requires a container_image")
        if worker_execution == "process" and result.get("container_image"):
            raise ValueError("JiuwenSwarm process Worker cannot use a container_image")
        result["worker_execution"] = worker_execution
    for key in ("source_dir", "python_executable", "environment"):
        if result[key] is not None:
            text(result[key], key)
            path = Path(result[key])
            absolute = Path(
                os.path.abspath(Path(base_dir or Path.cwd()) / path if not path.is_absolute() else path)
            )
            # Resolving a POSIX venv's python symlink selects the base interpreter
            # and silently loses all independently installed backend packages.
            result[key] = str(absolute if key == "python_executable" else absolute.resolve())
    if selected.external and not (
        result.get("container_image") or (backend == "jiuwenswarm" and worker_execution == "broker")
    ):
        if result["source_dir"] is None or result["python_executable"] is None:
            raise ValueError(
                "External harness requires fixed source_dir and independent python_executable"
            )
        if not selected.model_api and result["model_api"] != "auto":
            raise ValueError("Selected harness does not expose model_api")
    elif not selected.external and any(result[key] is not None for key in ("source_dir", "python_executable", "environment")):
        raise ValueError("Bundled harness uses its own resources and current interpreter")
    return result


def native_llm(config):
    if config.get("environment") is not None and (
        config.get("worker_execution") != "broker" and not config.get("container_image")
    ):
        from corsi.agents.registry import resolve

        checked = resolve(harness(config["backend"]).environment_check)(config["environment"])
        if any(checked[key] != config[key] for key in ("source_dir", "python_executable")):
            raise ValueError("Native backend paths differ from managed environment")
    if config.get("container_image"):
        llm = dict(
            api_key="task-local-placeholder",
            base_url="http://model-egress:8080/v1",
            model_name=text(os.environ.get(config["model_env"]), "model_env"),
        )
    else:
        llm = {
            key: text(os.environ.get(config[source]), source)
            for key, source in (
                ("api_key", "api_key_env"),
                ("base_url", "base_url_env"),
                ("model_name", "model_env"),
            )
        }
    llm["max_tokens"] = config["max_tokens"]
    if harness(config["backend"]).model_api:
        llm["model_api"] = (
            harness(config["backend"]).wire_api
            if config.get("container_image") and config["backend"] != "miniagent"
            else config["model_api"]
        )
        llm.update(
            {key: config[key] for key in ("reasoning_effort", "llm_max_retries") if key in config}
        )
    return llm


def miniagent_web(config):
    return {
        field: text(os.environ.get(config[reference]), reference)
        for field in ("fetch_url", "search_url", "api_key")
        if (reference := f"web_{field}_env") in config and config[reference] is not None
    }


def native_options(config):
    selected = harness(config["backend"])
    if selected.execution_options:
        return resolve(selected.execution_options)(config)
    options = dict(max_turns=config["max_turns"], timeout=config["timeout"])
    options.update(
        {
            key: config[key]
            for key in (
                "container_image",
                "enable_file_tools",
                "model_only_network",
                "trusted_model_gateway",
                "runtime_identity",
            )
            if key in config
        }
    )
    if config.get("upstream_stream") and (
        config.get("trusted_model_gateway") or config["backend"] == "miniagent"
    ):
        options["upstream_stream"] = True
    if "max_calls" in config and (config.get("container_image") or config["backend"] == "miniagent"):
        options["max_calls"] = config["max_calls"]
    if harness(config["backend"]).external:
        options.update(
            source_dir=config["source_dir"], python_executable=config["python_executable"]
        )
        if "prompt_profile" in config:
            options["prompt_profile"] = config["prompt_profile"]
            if config["prompt_profile"] in ("qa_text_v1", "qa_skill_v1"):
                from corsi.agents.jiuwenswarm.runner import prompt_profile_identity

                if config.get("prompt_profile_identity") != prompt_profile_identity(
                    config["prompt_profile"]
                ):
                    raise ValueError(
                        "Jiuwen prompt profile runtime identity changed before execution"
                    )
                options["allowed_tools"] = (
                    ("read_file",) if config["prompt_profile"] == "qa_skill_v1" else ()
                )
        if config.get("container_image"):
            options.update(
                max_calls=config.get("max_calls", config["max_turns"]),
                gateway_reasoning_effort=config.get("reasoning_effort"),
            )
    return options
