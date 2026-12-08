# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Select the Broker needed by active Recipe components."""

import json
import os
import re
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from urllib.parse import urlsplit

from corsi.adapters.workers.client import AgentClient
from corsi.agents.registry import HARNESSES
from corsi.substrate.configuration import active_reference
from corsi.substrate.sandbox.payload import TRANSPORT, validate_call_budget

WORKER_TYPE = (AgentClient.__module__, AgentClient.__name__)
NATIVE_TYPES = {
    ("corsi.adapters.targets.harness.legacy", "SnapshotHarness"),
    ("corsi.adapters.targets.harness.agent", "AgentTarget"),
    WORKER_TYPE,
}
CONTINUOUS_SESSION = ("library.common.operators.optimize.continuous_session_mutator", "ContinuousSessionMutator")

BROKER_ENV = "CORSI_BROKER_URL", "CORSI_BROKER_SECRET_FILE"
_CONNECTION_POLICY = ContextVar("corsi_broker_connection_policy", default=None)
_ARTIFACT_STORES = ContextVar("corsi_broker_artifact_stores", default=None)
_MODEL_CALL_CAP = ContextVar("corsi_broker_model_call_cap", default=None)


def validate_artifact_stores(stores):
    if not isinstance(stores, dict):
        raise ValueError("artifact_stores must be a mapping")
    for name, declaration in stores.items():
        if not isinstance(name, str) or not re.fullmatch(r"CORSI_[A-Z0-9_]+_ARTIFACTS", name):
            raise ValueError("Invalid artifact store environment name")
        keys = set(declaration) if isinstance(declaration, dict) else set()
        if keys == {"target_source"} and declaration["target_source"] == "artifacts":
            continue
        directory = declaration.get("dataset_cache") if keys == {"dataset_cache"} else None
        if not isinstance(directory, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", directory):
            raise ValueError("Artifact stores require an environment name and a cache or source location")


@contextmanager
def model_call_cap(value):
    token = _MODEL_CALL_CAP.set(value)
    try:
        yield
    finally:
        _MODEL_CALL_CAP.reset(token)


@contextmanager
def experiment_environment(config, root, dataset_cache):
    with model_call_cap(config.get("broker", {}).get("max_calls")):
        with experiment_artifact_stores(config, root, dataset_cache):
            yield


def artifact_store_paths(config, dataset_cache):
    declarations = config.get("artifact_stores", {})
    if not declarations:
        return {}
    from corsi.adapters.benchmarks.binding import experiment_name

    name = experiment_name(config["benchmark"])
    cache = Path(dataset_cache or Path.home() / ".cache/corsi" / name)
    resolved = {}
    for name, declaration in declarations.items():
        if "target_source" in declaration:
            source = config["agent"]["target"].get("source_environment")
            if not source:
                raise ValueError(f"Configure agent.target.source_environment for {name}")
            directory = Path(source) / declaration["target_source"]
        else:
            directory = Path(os.environ.get(name) or cache / declaration["dataset_cache"])
        resolved[name] = str(directory.resolve())
    return resolved


@contextmanager
def experiment_artifact_stores(config, root, dataset_cache):
    """Use the same storage directory for dataset preparation and local Broker Tasks."""
    declarations = config.get("artifact_stores", {})
    if not declarations:
        yield
        return
    from corsi.substrate.storage._archive_storage import ensure_directory, read_regular
    from corsi.views.publication import publish

    receipt = "reports/artifact-stores.json"
    if (root / receipt).is_file():
        resolved = json.loads(read_regular(root, receipt))
        if set(resolved) != set(declarations):
            raise ValueError("Frozen artifact store declarations differ from the experiment")
    else:
        resolved = artifact_store_paths(config, dataset_cache)
        for name, declaration in declarations.items():
            directory = Path(resolved[name])
            if "dataset_cache" in declaration:
                ensure_directory(directory)
            elif not directory.is_dir():
                raise ValueError(f"Prepare the declared artifact store for {name}")
        publish(root, receipt, json.dumps(resolved, indent=2))
    previous = {name: os.environ.get(name) for name in resolved}
    for name, directory in resolved.items():
        if previous[name] is not None and Path(previous[name]).resolve() != Path(directory):
            raise ValueError(f"Restore the recorded {name} before resuming")
        if not Path(directory).is_dir():
            raise ValueError(f"Restore the recorded artifact store for {name}")
    token = _ARTIFACT_STORES.set(resolved)
    os.environ.update(resolved)
    try:
        yield
    finally:
        _ARTIFACT_STORES.reset(token)
        for name, previous_value in previous.items():
            if previous_value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = previous_value


def hotfix_environment(kernel, role):
    """Give a revised Worker its own gateway without changing another component's env."""
    revision = kernel.round_configuration.components.get(role, 0)
    if not revision:
        return None
    cache = getattr(kernel, "hotfix_environments", {})
    key = role, revision
    binding = kernel.operators[role]
    worker = kernel.round_configuration.worker(role) if role in ("diagnose", "optimize", "filter") else None
    config = dict(orchestrator=dict(operators={role: binding}), worker=worker, loop=dict(max_attempts=1))
    selected = list(requirements(config))
    if not selected:
        return None
    from corsi.substrate.sandbox.local_broker import prepare
    from corsi.substrate.storage._archive_storage import durable_publish, encode_json, read_regular

    root = kernel.archive.directory / "hotfix" / "brokers"
    root.mkdir(parents=True, exist_ok=True)
    path = f"{role}-{revision}.json"
    pinned = json.loads(read_regular(root, path)) if (root / path).exists() else None
    policy = _CONNECTION_POLICY.get() or {}
    current_environment = tuple(os.environ.get(name) for name in BROKER_ENV)
    external = any(current_environment) and current_environment != policy.get("local_environment")
    if pinned is not None and external:
        raise ValueError(
            "Resume requires the recorded local Broker. Unset CORSI_BROKER_URL and CORSI_BROKER_SECRET_FILE."
        )
    if external:
        client = external_client()
        check_external_budgets(client, selected)
        return None
    if key in cache:
        return cache[key]
    # Policy and provenance are independent of the initial Target's gateway;
    # changing optimizer credentials must never reconfigure Target evaluation.
    url, secret, provenance = prepare(
        *local_request(selected), pinned=pinned, offline=policy.get("offline", False), cancelled=kernel.cancelled
    )
    if pinned is None:
        durable_publish(root / path, encode_json(provenance))
    environment = dict(zip(BROKER_ENV, (url, str(secret)), strict=False))
    cache[key] = environment
    kernel.hotfix_environments = cache
    return environment


def container_session_options(config):
    reference = config.get("orchestrator", {}).get("operators", {}).get("optimize", {})
    options = reference.get("config", {})
    sandbox = options.get("sandbox", {})
    implementation = (reference.get("module"), reference.get("name"))
    if implementation != CONTINUOUS_SESSION or config.get("loop", {}).get("max_attempts") == 0:
        return None
    if isinstance(sandbox, dict) and sandbox.get("profile") == "container":
        return options
    return None


def requirements(config):
    from corsi.doctor import nodes

    options = container_session_options(config)
    if options:
        session = options["session"]
        driver = session["driver"]
        yield (
            dict(
                container_image=options["sandbox"]["image"],
                backend=session["backend"],
                worker=True,
                native_session=True,
                model=session["model"],
                api_key_env=driver.get("api_key_env", "OPENAI_API_KEY"),
                base_url_env=driver.get("base_url_env", "OPENAI_BASE_URL"),
                max_turns=driver.get("max_turns", 1),
                timeout=options.get("timeout", 1200),
            ),
            HARNESSES.get(session["backend"]),
        )
    for path, item in nodes(config):
        component = item.get("module"), item.get("name")
        if not all(isinstance(value, str) for value in component):
            continue
        if component not in NATIVE_TYPES or not active_reference(config, path):
            continue
        options = item["config"]
        if component == WORKER_TYPE:
            from corsi.adapters.shared.worker_options import operation_config

            options = AgentClient.normalize_config(options, base_dir=Path.cwd())
            if options.get("container_image"):
                backend = HARNESSES[options["backend"]]
                for operation in options["operations"]:
                    yield dict(operation_config(options, operation), worker=True), backend
            continue
        backend = HARNESSES.get(options.get("backend"))
        if backend and backend.container_entry and options.get("container_image"):
            yield options, backend


def gateway_policy(selected):
    gateways = {}
    configured_cap = _MODEL_CALL_CAP.get()
    raw_cap = configured_cap or os.environ.get("CORSI_BROKER_MAX_CALLS", "11")
    try:
        cap = int(raw_cap)
        if cap <= 0:
            raise ValueError
    except ValueError as exc:
        raise ValueError("CORSI_BROKER_MAX_CALLS must be a positive integer") from exc
    for options, _ in selected:
        worker_cap = cap
        if options.get("worker"):
            requested = options.get("max_calls", options.get("max_turns"))
            if configured_cap is None and "CORSI_BROKER_MAX_CALLS" not in os.environ:
                worker_cap = requested
        check_task_budget(options, worker_cap)
        env_names = {
            "api_key": options.get("api_key_env", "OPENAI_API_KEY"),
            "base_url": options.get("base_url_env", "OPENAI_BASE_URL"),
            "model_name": options.get("model_env", "MODEL_NAME"),
        }
        if options.get("native_session"):
            del env_names["model_name"]
        for name in env_names.values():
            if not os.environ.get(name):
                raise ValueError(f"Set {name} for the local Broker model gateway")
        llm = {key: os.environ[name] for key, name in env_names.items()}
        if options.get("native_session"):
            llm["model_name"] = options["model"]
        endpoint = urlsplit(llm["base_url"])
        if endpoint.scheme not in ("http", "https") or not endpoint.hostname:
            raise ValueError("Broker model gateway requires an HTTP(S) base URL")
        if endpoint.hostname in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError("Set a model base URL reachable from Docker, such as host.docker.internal")
        llm.update(max_tokens=65536, reasoning_effort=options.get("reasoning_effort"))
        model = llm["model_name"]
        entry = dict(llm=llm, max_calls=cap, timeout=900)
        if model in gateways:
            current = gateways[model]
            if any(current[key] != value for key, value in entry.items()):
                raise ValueError("One Broker model name cannot select different credential or reasoning policies")
        else:
            current = gateways[model] = entry
        if options.get("backend") == "liteagent" and not options.get("worker"):
            from adapters.targets.harness.liteagent import web_options

            web = web_options(options)
            if web and current.setdefault("web", web) != web:
                raise ValueError("One Broker model name cannot select different document services")
        if options.get("worker"):
            current["worker_max_calls"] = max(current.get("worker_max_calls", 0), worker_cap)
            current["worker_timeout"] = max(current.get("worker_timeout", 0), options["timeout"])
    return dict(gateways=gateways)


def required_capabilities(selected):
    capabilities = {"physical_max_calls"}
    for options, backend in selected:
        if options.get("native_session"):
            capabilities.add("native_session_v1")
        elif options.get("worker"):
            if options["backend"] == "liteagent":
                capabilities.update(("native_worker_v1", "liteagent_workspace_worker"))
            elif options["backend"] == "jiuwenswarm":
                capabilities.add("jiuwenswarm_worker")
        if options.get("backend") == "liteagent":
            capabilities.update(("independent_liteagent_call_budget", "liteagent_task_gateway"))
        if backend is None:
            continue
        if backend.wire_api == "responses":
            capabilities.update(("responses_sse", "responses_tool_policy"))
        if backend.wire_api == "messages":
            capabilities.add("messages_sse")
        if backend.chat_sse_capability:
            capabilities.add(backend.chat_sse_capability)
        if options.get("backend") == "claude":
            capabilities.add("claude_messages")
        if backend.artifact_mounts:
            capabilities.add(options["backend"].replace("-", "_") + "_artifact")
    return capabilities


def local_request(selected):
    policy = gateway_policy(selected)
    stores = _ARTIFACT_STORES.get()
    if stores:
        policy["artifact_stores"] = stores
    return (
        {item["container_image"] for item, _ in selected},
        required_capabilities(selected),
        policy,
    )


def external_client(names=BROKER_ENV):
    values = [os.environ.get(name) for name in names]
    if not any(values):
        return None
    if not all(values):
        raise ValueError("Configure both " + " and ".join(names))
    from corsi.substrate.sandbox.client import BrokerClient

    return BrokerClient(values[0], Path(values[1]).read_text().strip())


def check_external_budgets(client, selected):
    health = client.health()
    if not isinstance(health, dict):
        raise ValueError("External Broker returned invalid health metadata")
    limits = health.get("gateway_max_calls")
    if limits is None:
        raise ValueError("Upgrade the external Broker to advertise call budgets before dispatch")
    if not isinstance(limits, dict):
        raise ValueError("External Broker returned invalid call budgets")
    capabilities = health.get("capabilities")
    capability_error = "Upgrade the external Broker to support required Task transport capabilities"
    if health.get("transport") != TRANSPORT or not isinstance(capabilities, list):
        raise ValueError(capability_error)
    if not all(isinstance(item, str) for item in capabilities):
        raise ValueError(capability_error)
    if not required_capabilities(selected) <= set(capabilities):
        raise ValueError(capability_error)
    worker_limits = health.get("gateway_worker_max_calls", {})
    if any(options.get("worker") for options, _ in selected) and not isinstance(worker_limits, dict):
        raise ValueError("External Broker returned invalid Worker call budgets")
    for options, _ in selected:
        model = options.get("model") or os.environ.get(options.get("model_env", "MODEL_NAME"))
        limit = worker_limits.get(model, limits.get(model)) if options.get("worker") else limits.get(model)
        if type(limit) is not int or limit <= 0:
            raise ValueError("External Broker has no call budget for the selected model")
        check_task_budget(options, limit)


def check_task_budget(options, cap):
    turns = options.get("max_turns")
    if options.get("worker"):
        validate_call_budget(None, options.get("max_calls", turns), cap)
        return
    logical_steps = turns if options.get("backend") == "liteagent" else None
    physical_default = cap if logical_steps is not None else turns
    validate_call_budget(logical_steps, options.get("max_calls", physical_default), cap)


def readiness(config, *, offline, cancelled, experiment=None, dataset_cache=None):
    from corsi.doctor import check

    try:
        selected = list(requirements(config))
        if not selected:
            return []
        client = external_client()
        if client:
            check_external_budgets(client, selected)
            return [
                check(
                    "broker.readiness",
                    "pass",
                    "External Broker authenticated; selected call budgets valid",
                )
            ]
        from corsi.substrate.sandbox.local_broker import prepare

        images, capabilities, policy = local_request(selected)
        stores = artifact_store_paths(experiment or {}, dataset_cache)
        if stores:
            policy["artifact_stores"] = stores
        ready = prepare(images, capabilities, policy, offline=offline, probe=True, cancelled=cancelled)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
        return [check("broker.readiness", "fail", "Manual setup required", remediation=str(exc))]
    return [
        check(
            "broker.readiness",
            "pass" if ready else "warn",
            "Shared Broker is ready"
            if ready
            else "CO-RSI will prepare matching images and a Broker on first execution",
        )
    ]


@contextmanager
def connection(config, root, *, offline, cancelled, path="reports/local-broker.json"):
    """Keep revision dispatch under the same connection and offline policy."""
    token = _CONNECTION_POLICY.set(dict(offline=offline))
    try:
        with _connection(config, root, offline=offline, cancelled=cancelled, path=path):
            yield
    finally:
        _CONNECTION_POLICY.reset(token)


@contextmanager
def _connection(config, root, *, offline, cancelled, path):
    from corsi.reports.publication import publish
    from corsi.substrate.storage._archive_storage import read_regular

    selected = list(requirements(config))
    if not selected:
        yield
        return
    pinned = json.loads(read_regular(root, path)) if (root / path).exists() else None
    if pinned is not None and any(os.environ.get(name) for name in BROKER_ENV):
        raise ValueError(
            "Resume requires the recorded local Broker. Unset CORSI_BROKER_URL and CORSI_BROKER_SECRET_FILE."
        )
    client = external_client()
    if client:
        check_external_budgets(client, selected)
        yield
        return

    from corsi.substrate.sandbox.local_broker import prepare

    url, secret, provenance = prepare(
        *local_request(selected),
        pinned=pinned,
        offline=offline,
        cancelled=cancelled,
    )
    if pinned is None:
        publish(root, path, json.dumps(provenance, indent=2))
    os.environ.update(zip(BROKER_ENV, (url, str(secret)), strict=True))
    _CONNECTION_POLICY.get()["local_environment"] = tuple(os.environ.get(name) for name in BROKER_ENV)
    try:
        yield
    finally:
        for name in BROKER_ENV:
            os.environ.pop(name, None)
