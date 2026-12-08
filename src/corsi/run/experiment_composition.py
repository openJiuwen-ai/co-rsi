# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Strict C-only YAML selection, compiled into the existing Experiment contract."""

import hashlib
import json
import re
from copy import deepcopy
from pathlib import Path

import yaml

from corsi.run.experiment import ExperimentError, _keys, _merge, _no_secrets
from corsi.substrate.configuration import json_copy
from corsi.substrate.yaml_config import load_configuration

METHOD_STRATEGIES = dict(component="component_rca", gepa="gepa", ace="ace", opro="opro", ahe="ahe")
MODES = frozenset(("baseline", "evolution", "transfer"))
ALGORITHM_FIELDS = frozenset(("edit_budget", "max_evidence_chars"))
RESOURCE_FIELDS = frozenset(("editable_components", "readonly_components", "modules", "objective"))
EVALUATION_FIELDS = (
    "repetitions",
    "execution_timeout",
    "grading_timeout",
    "total_timeout",
    "recovery",
)


def read_document(path, *, check_secrets=True, content=None, limit_kib=1024):
    """Use the same strict loader as V1, without normalizing partial fragments."""
    try:
        resolved = Path(path).resolve(strict=content is None)
        raw = resolved.read_bytes() if content is None else content
    except OSError as exc:
        raise ExperimentError("Experiment configuration file is missing or unreadable") from exc
    if len(raw) > limit_kib * 1024:
        raise ExperimentError(f"Experiment YAML exceeds size limit of {limit_kib} KiB")
    try:
        value = json_copy(load_configuration(raw))
    except yaml.YAMLError as exc:
        detail = getattr(exc, "problem", None)
        suffix = f": {detail}" if detail else ""
        raise ExperimentError(f"Invalid experiment YAML: {resolved.name}{suffix}") from exc
    except (TypeError, ValueError, RecursionError) as exc:
        raise ExperimentError("Invalid experiment YAML: " + resolved.name) from exc
    if not isinstance(value, dict):
        raise ExperimentError("Experiment must be a mapping")
    if check_secrets:
        _no_secrets(value)
    return resolved, value, dict(path=str(resolved), sha256=hashlib.sha256(raw).hexdigest())


def _reference(value, owner):
    if not isinstance(value, str) or not value.strip():
        raise ExperimentError("Composition references must be nonempty file paths")
    return (owner.parent / value).resolve()


def _paths(value, owner, sources):
    """Resolve paths where declared, including paths in selected runtime patches."""
    value = deepcopy(value)
    agent = value.get("agent", {})
    if isinstance(agent, dict):
        if "components_file" in agent:
            from corsi.agents.components import read_yaml, rules

            if "components" in agent:
                raise ExperimentError("Use components_file OR frozen components mapping")
            path = _reference(agent.pop("components_file"), owner).resolve(strict=True)
            raw = path.read_bytes()
            if len(raw) > 65536:
                raise ExperimentError("Component declaration exceeds size limit")
            agent["components"] = rules(read_yaml(raw))
            sources.append(dict(path=str(path), sha256=hashlib.sha256(raw).hexdigest()))
        from corsi.run.harness import legacy_container_environment

        if agent.get("environment") is not None and not legacy_container_environment(agent):
            agent["environment"] = str(_reference(agent["environment"], owner).resolve())
        worker = agent.get("worker")
        if isinstance(worker, dict) and worker.get("environment") is not None:
            worker["environment"] = str(_reference(worker["environment"], owner).resolve())
    budget = value.get("loop", {}).get("budget", {}) if isinstance(value.get("loop", {}), dict) else {}
    if isinstance(budget, dict) and budget.get("price_file") is not None:
        budget["price_file"] = str(_reference(budget["price_file"], owner).resolve())
    benchmark = value.get("benchmark", {})
    if isinstance(benchmark, dict):
        from corsi.adapters.benchmarks.binding import resolve_input_paths

        resolve_input_paths(benchmark, owner.parent)
    return value


def _algorithm(fragment):
    _keys(fragment, ("id", "evolution", "training", "recipe", "loop", "orchestrator"), "method")
    if "evolution" in fragment:
        _keys(fragment["evolution"], ALGORITHM_FIELDS | {"strategy"}, "method evolution")
    if "loop" in fragment:
        _keys(fragment["loop"], ("max_attempts",), "method loop")
    if "orchestrator" in fragment:
        _keys(fragment["orchestrator"], ("config", "operators"), "method orchestrator")
    if fragment.get("training") is not None:
        _keys(fragment["training"], ("num_epochs", "batch_size"), "method training")


def _runtime_patch(patch, *, benchmark=False):
    _keys(
        patch,
        ("agent", "evaluation") if benchmark else ("agent", "evolution", "loop", "evaluation", "orchestrator"),
        "benchmark runtime patch" if benchmark else "method runtime patch",
    )
    if "agent" in patch:
        _keys(
            patch["agent"],
            ("target", "worker") if benchmark else ("target", "worker", "resources", "components", "components_file"),
            "runtime Agent patch",
        )
        for role in ("target", "worker"):
            if role in patch["agent"] and not isinstance(patch["agent"][role], dict):
                raise ExperimentError("Runtime role options must be mappings")
            if benchmark and role in patch["agent"]:
                _keys(
                    patch["agent"][role],
                    (
                        "max_tokens",
                        "max_retry_tokens",
                        "max_turns",
                        "max_calls",
                        "timeout",
                        "llm_max_retries",
                        "max_retries",
                    ),
                    "benchmark execution budget",
                )
    if "evolution" in patch:
        _keys(patch["evolution"], RESOURCE_FIELDS, "runtime resource policy")
    if "evaluation" in patch:
        _keys(patch["evaluation"], EVALUATION_FIELDS, "runtime evaluation")
    if "loop" in patch:
        _keys(
            patch["loop"],
            ("stage_timeout", "total_timeout", "budget", "max_retries", "concurrency"),
            "runtime loop patch",
        )
    if "orchestrator" in patch:
        _keys(patch["orchestrator"], ("operators",), "runtime operator wiring")


def _overrides(value):
    _keys(
        value,
        ("agent", "loop", "evaluation", "training", "benchmark", "orchestrator"),
        "composition overrides",
    )
    if "orchestrator" in value:
        _keys(value["orchestrator"], ("config", "operators"), "overridden orchestrator")
    if "agent" in value:
        _keys(value["agent"], ("target", "worker"), "overridden Agent options")
        for options in value["agent"].values():
            if not isinstance(options, dict) or set(options) & {
                "backend",
                "source_dir",
                "environment",
                "python_executable",
            }:
                raise ExperimentError("Overrides cannot replace a Harness or resource runtime")
    if "loop" in value:
        _keys(
            value["loop"],
            ("budget", "concurrency", "stage_timeout", "total_timeout", "max_attempts"),
            "overridden loop",
        )
    if "evaluation" in value:
        _keys(value["evaluation"], EVALUATION_FIELDS, "overridden evaluation")
    if "training" in value and value["training"] is not None:
        _keys(value["training"], ("num_epochs", "batch_size"), "overridden training")
    if "benchmark" in value:
        _keys(value["benchmark"], ("config",), "overridden Benchmark selection")
        if "config" in value["benchmark"]:
            _keys(value["benchmark"]["config"], ("counts", "seed"), "overridden data sampling")


def _limits(config):
    evaluation, loop = config["evaluation"], config["loop"]
    counts = config["benchmark"]["config"].get("counts", dict(train=0, val=0, test=0))
    from corsi.adapters.benchmarks.pinned_data import full_pool

    if full_pool(counts):
        return
    per_task = evaluation.get("execution_timeout") or config["agent"]["target"].get("timeout", 120) + 120
    grading = evaluation.get("grading_timeout") or 10
    complete = max(counts.values()) * (per_task + grading) + 60
    if evaluation.get("total_timeout") is None:
        evaluation["total_timeout"] = complete
    if loop.get("stage_timeout") is None:
        if loop["max_attempts"] == 0:
            loop["stage_timeout"] = complete
            return
        search = (config.get("orchestrator") or {}).get("config", {})
        worker_time = config["agent"]["worker"].get("timeout", 600)
        loop["stage_timeout"] = max(
            complete,
            (counts["train"] + counts["val"]) * (per_task + grading)
            + worker_time * (search.get("debugger_max_tasks", 0) + 4)
            + 60,
        )


def composition_sha(config, composition):
    selection = {key: composition[key] for key in ("mode", "method_id")}
    raw = json.dumps(
        dict(config=config, execution_selection=selection),
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
    ).encode()
    return hashlib.sha256(raw).hexdigest()


def verify_frozen(resolved, config):
    """Verify frozen metadata/configuration without reopening original references."""
    wire = resolved.get("config")
    version = resolved.get("schema_version")
    if type(version) is not int or version not in (1, 2, 3):
        raise ExperimentError("Unsupported frozen experiment schema_version")
    schema = 3 if version == 3 else 1
    for document in (wire, config):
        if (
            not isinstance(document, dict)
            or type(document.get("schema_version")) is not int
            or document["schema_version"] != schema
        ):
            raise ExperimentError(f"Frozen execution configuration must use schema_version: {schema}")
    if version != 2:
        raw = json.dumps(wire, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
        expected = hashlib.sha256(raw).hexdigest()
    else:
        composition = resolved.get("composition")
        _keys(
            composition,
            ("mode", "method_id", "harness_backend", "references"),
            "frozen composition",
        )
        selection_error = "Frozen composition selection differs from its configuration"
        if set(composition) != {"mode", "method_id", "harness_backend", "references"}:
            raise ExperimentError(selection_error)
        mode, method = composition["mode"], composition["method_id"]
        if not isinstance(mode, str) or mode not in MODES:
            raise ExperimentError(selection_error)
        if not isinstance(method, str) or method not in METHOD_STRATEGIES:
            raise ExperimentError(selection_error)
        if composition["harness_backend"] != wire.get("agent", {}).get("backend"):
            raise ExperimentError(selection_error)
        refs = composition["references"]
        if not isinstance(refs, dict) or set(refs) != {"harness", "dataset", "method"}:
            raise ExperimentError("Frozen composition requires all three source roles")
        sources = resolved.get("sources")
        if not isinstance(sources, list):
            raise ExperimentError("Frozen composition source identities are missing")
        for ref in refs.values():
            source_error = "Frozen composition source roles differ from recorded sources"
            if not isinstance(ref, dict) or set(ref) != {"path", "sha256"}:
                raise ExperimentError(source_error)
            if not isinstance(ref["path"], str) or not ref["path"]:
                raise ExperimentError(source_error)
            checksum = ref["sha256"]
            if not isinstance(checksum, str) or not re.fullmatch("[0-9a-f]{64}", checksum) or ref not in sources:
                raise ExperimentError(source_error)
        mode = composition["mode"]
        if mode == "evolution":
            if (
                wire.get("loop", {}).get("max_attempts", 0) <= 0
                or wire.get("transfer_from")
                or wire.get("evolution", {}).get("strategy") != METHOD_STRATEGIES[composition["method_id"]]
            ):
                raise ExperimentError("Frozen evolution mode differs from its configuration")
        elif (
            wire.get("loop", {}).get("max_attempts") != 0
            or wire.get("training") is not None
            or bool(wire.get("transfer_from")) != (mode == "transfer")
        ):
            raise ExperimentError("Frozen zero-search mode differs from its configuration")
        expected = composition_sha(wire, composition)
    if resolved.get("sha256") != expected:
        raise ExperimentError("Frozen experiment configuration or selection changed; use a new output directory")
    # Interpret supported predecessor terms only after verifying their original
    # hash. Never substitute a newly computed canonical hash for stored identity.
    from corsi.compatibility import experiment as canonical_experiment

    interpreted = canonical_experiment(wire)
    canonical_experiment(config)  # Reject ambiguous aliases even when wire == view.
    if config != wire and config != interpreted:
        raise ExperimentError("Frozen experiment metadata and configuration differ")
    return True


def validate_action(resolved, action):
    if resolved.get("schema_version") == 2:
        verify_frozen(resolved, resolved["config"])
        mode = resolved["composition"]["mode"]
    else:
        mode = resolved["config"].get("mode")
    if mode is None:
        return True
    if mode == "evolution" and resolved.get("schema_version") == 3 and action == "evaluate":
        return True
    if action != "prepare" and action != ("run" if mode == "evolution" else "evaluate"):
        raise ExperimentError(
            "Experiment mode " + mode + " requires corsi " + ("run" if mode == "evolution" else "evaluate")
        )
    return True


def _workspace_fragment(entry, fragment, role, mode):
    # Earlier Lab baseline/transfer drafts may still refer to removed fragments.
    # Match only the known workspace layouts and the exact old reference paths.
    if mode in ("baseline", "transfer") and role in ("dataset", "method") and not fragment.exists():
        structured = (
            entry.parts[-6:-2] == ("local_runs", ".rsi_lab", "configs", "datasets")
            and entry.name == "baseline.yaml"
            and role == "method"
            and mode == "baseline"
        )
        generated = entry.parts[-5:-1] == ("local_runs", ".rsi_lab", "configs", "generated")
        if structured or generated:
            root = entry.parents[5 if structured else 4]
            if fragment.is_relative_to(root):
                from corsi.run.profiles import _SOURCE_ROOT

                path = _SOURCE_ROOT / "config/legacy/workspace_experiment_fragments.json"
                content = json.loads(path.read_text(encoding="utf-8")).get(fragment.relative_to(root).as_posix())
                if content is not None:
                    return read_document(fragment, content=content.encode())
    return read_document(fragment)


def _compose_experiment(path, *, document=None, _raw=False):
    from corsi.agents.registry import harness as registered_harness
    from corsi.run.experiment import _bind_evolution, _validate_config

    entry_path, entry, entry_source = read_document(path) if document is None else document
    _no_secrets(entry)
    _keys(
        entry,
        (
            "schema_version",
            "name",
            "harness",
            "dataset",
            "method",
            "mode",
            "overrides",
            "transfer_from",
            "transfer_resources",
        ),
        "composition entry",
    )
    if type(entry.get("schema_version")) is not int or entry["schema_version"] != 2 or entry.get("mode") not in MODES:
        raise ExperimentError("Composition requires schema_version: 2 and a valid mode")
    if not isinstance(entry.get("name"), str) or not entry["name"].strip():
        raise ExperimentError("Experiment name is required")
    mode = entry["mode"]
    if mode != "transfer" and set(entry) & {"transfer_from", "transfer_resources"}:
        raise ExperimentError("Transfer fields require mode: transfer")
    sources, fragments, refs = [entry_source], {}, {}
    for role in ("harness", "dataset", "method"):
        reference = _reference(entry.get(role), entry_path)
        fragment_path, fragment, source = _workspace_fragment(entry_path, reference, role, mode)
        if fragment_path == entry_path:
            raise ExperimentError("Composition reference cycle")
        if "extends" in fragment:
            raise ExperimentError("Composition fragments cannot contain extends or other references")
        fragments[role] = fragment_path, fragment
        sources.append(source)
        refs[role] = source
    harness_path, runtime = fragments["harness"]
    _keys(runtime, ("config", "methods", "benchmarks", "data_variants"), "Harness fragment")
    from corsi.compatibility import experiment as canonical_experiment

    base = canonical_experiment(runtime.get("config"))
    _keys(
        base,
        (
            "schema_version",
            "agent",
            "loop",
            "evaluation",
            "orchestrator",
            "system_prompt",
            "evolution",
            "training",
        ),
        "Harness configuration",
    )
    if (
        base.get("schema_version") != 1
        or base.get("loop", {}).get("max_attempts") != 0
        or base.get("training") is not None
    ):
        raise ExperimentError("Harness config must be a complete zero-search baseline skeleton")
    if isinstance(base.get("evolution"), dict) and set(base["evolution"]) - (RESOURCE_FIELDS | {"strategy"}):
        raise ExperimentError("Harness baseline skeleton cannot define algorithm parameters")
    backend = base.get("agent", {}).get("backend")
    registered_harness(backend)
    methods, benchmarks = runtime.get("methods", {}), runtime.get("benchmarks", {})
    if not isinstance(methods, dict) or not isinstance(benchmarks, dict):
        raise ExperimentError("Harness methods and benchmarks must be mappings")
    methods = {name: canonical_experiment(patch) for name, patch in methods.items()}
    benchmarks = {name: canonical_experiment(patch) for name, patch in benchmarks.items()}
    for method_id, patch in methods.items():
        if method_id not in METHOD_STRATEGIES:
            raise ExperimentError("Unknown Harness method adapter")
        _runtime_patch(patch)
    for patch in benchmarks.values():
        _runtime_patch(patch, benchmark=True)
    method_path, method = fragments["method"]
    _algorithm(method)
    method_id = method.get("id")
    if (
        method_id not in METHOD_STRATEGIES
        or method.get("evolution", {}).get("strategy") != METHOD_STRATEGIES[method_id]
    ):
        raise ExperimentError("Method id and strategy must describe the same supported algorithm")
    if method_id not in methods:
        raise ExperimentError("Selected method has no Harness runtime adapter")
    algorithm_fields = ("evolution", "training", "loop", "orchestrator")
    algorithm = {key: deepcopy(method[key]) for key in algorithm_fields if key in method}
    from corsi.substrate.configuration import integer

    for key in ("edit_budget", "max_evidence_chars"):
        if key in algorithm["evolution"] and not (
            key == "edit_budget" and method_id == "ahe" and algorithm["evolution"][key] is None
        ):
            integer(algorithm["evolution"][key], key, 1)
    if method_id == "component":
        if "recipe" in method:
            raise ExperimentError("Component method cannot select a native Recipe")
        if not isinstance(algorithm.get("training"), dict) or set(algorithm["training"]) != {
            "num_epochs",
            "batch_size",
        }:
            raise ExperimentError("Component method requires a complete training arrangement")
        for value in algorithm["training"].values():
            integer(value, "component training", 1)
    elif algorithm.get("training") is not None:
        raise ExperimentError("Native methods require training: null")
    dataset_path, data = fragments["dataset"]
    data = canonical_experiment(data)
    _keys(data, ("benchmark",), "dataset fragment")
    if set(data) != {"benchmark"} or not isinstance(data["benchmark"], dict):
        raise ExperimentError("Dataset fragment requires one complete benchmark mapping")
    from corsi.adapters.benchmarks.binding import experiment_entry, experiment_name

    reference = data["benchmark"]
    selected_benchmark = experiment_entry(reference)
    provider = selected_benchmark.dataset_provider() if selected_benchmark is not None else None
    name = experiment_name(reference)
    config = _paths(base, harness_path, sources)
    static = deepcopy(config)
    config.pop("evolution", None)
    config.pop("training", None)
    if method_id != "component":
        config["orchestrator"] = {}
        if "recipe" in method and mode == "evolution":
            config["recipe"] = str(_reference(method["recipe"], method_path).resolve())
    config = _merge(config, algorithm)
    config = _merge(config, _paths(methods.get(method_id, {}), harness_path, sources))
    config = _merge(config, _paths(benchmarks.get(name, {}), harness_path, sources))
    config["benchmark"] = _paths(data, dataset_path, sources)["benchmark"]
    variants = runtime.get("data_variants", {})
    if not isinstance(variants, dict):
        raise ExperimentError("Harness data_variants must be a mapping")
    for by_benchmark in variants.values():
        if not isinstance(by_benchmark, dict):
            raise ExperimentError("Harness data variant benchmarks must be mappings")
        for allowed in by_benchmark.values():
            if (
                not isinstance(allowed, list)
                or not allowed
                or any(not isinstance(item, str) or not item for item in allowed)
            ):
                raise ExperimentError("Harness supported variants must be a list of names")
    benchmark_config = config["benchmark"].get("config", {})
    source = benchmark_config.get(
        "source",
        getattr(provider, "source", None),
    )
    allowed = variants.get(source, {}).get(name)
    if allowed is not None and reference.get("variant") not in allowed:
        raise ExperimentError(f"Harness does not support Benchmark variant {reference.get('variant')!r}")
    overrides = canonical_experiment(entry.get("overrides", {}))
    _overrides(overrides)
    config = _merge(config, _paths(overrides, entry_path, sources))
    if overrides.get("training") is not None:
        if method_id != "component":
            raise ExperimentError("Native methods require training: null")
        from corsi.substrate.configuration import integer

        for value in overrides["training"].values():
            integer(value, "overridden training", 1)
    from corsi.run.experiment import _benchmark_config

    _, benchmark_config = _benchmark_config(config["benchmark"], dataset_path.parent)
    counts = benchmark_config.get("counts", {})
    selected_scope = deepcopy(config.get("evolution", {}).get("editable_components", []))
    if mode == "evolution":
        config["loop"]["max_attempts"] = overrides.get("loop", {}).get(
            "max_attempts", algorithm.get("loop", {}).get("max_attempts")
        )
        if not counts.get("train") or not counts.get("val"):
            raise ExperimentError("Evolution requires Train and Gate members")
    else:
        if overrides.get("orchestrator"):
            raise ExperimentError("orchestrator overrides require mode: evolution")
        # Retain the selected Task/resources/evaluation, but do not load a
        # search sampler or an Agent editor into an independent evaluation.
        selected_agent = {key: deepcopy(value) for key, value in config["agent"].items() if key != "worker"}
        config["agent"] = dict(selected_agent, worker=deepcopy(static["agent"]["worker"]))
        config["evolution"] = deepcopy(static.get("evolution"))
        config["orchestrator"] = deepcopy(static["orchestrator"])
        config["training"] = None
        config["loop"]["max_attempts"] = 0
        if mode == "transfer":
            config["transfer_from"] = str(_reference(entry.get("transfer_from"), entry_path).resolve())
            config["transfer_resources"] = deepcopy(entry.get("transfer_resources", selected_scope))
    config["name"] = entry["name"]
    composition = dict(mode=mode, method_id=method_id, harness_backend=backend, references=refs)
    if _raw:
        _limits(config)
        if method_id == "component":
            for stage in ("diagnose", "optimize"):
                config["orchestrator"].get("operators", {}).pop(stage, None)
        return dict(schema_version=2, config=config, composition=composition, sources=sources)
    _bind_evolution(config, {})
    from corsi.adapters.benchmarks.pinned_data import full_pool

    if full_pool(counts):
        raise ExperimentError("Full-pool sampling requires the explicit V1 method entry and execution budgets")
    resolved = _validate_config(config, entry_path, sources)
    resolved.update(schema_version=2, composition=composition)
    resolved["sha256"] = composition_sha(resolved["config"], composition)
    verify_frozen(resolved, resolved["config"])
    return resolved


def compose_experiment(path, *, document=None, _raw=False):
    try:
        return _compose_experiment(path, document=document, _raw=_raw)
    except (KeyError, TypeError, AttributeError, OSError, RecursionError) as exc:
        raise ExperimentError("Invalid or incomplete composition: " + type(exc).__name__) from exc


def raw_composition(path):
    """Internal fixture helper: selected V1 fields before policy normalization."""
    return compose_experiment(path, _raw=True)
