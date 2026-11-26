# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Compatibility for the supported terminology transition.

Normalize only contract fields. User text, file bytes, external identifiers and
record IDs are never rewritten. Remove aliases in a future breaking release.
"""

from copy import deepcopy
from functools import wraps

SPLITS = {"gate": "val", "sealed": "test"}

# The old namespace remains readable as configuration data after its modules
# are removed. Split modules are resolved by the persisted implementation name.
_ADAPTER_OPERATOR_PREFIX = "corsi.adapters.operators."
_OPERATOR_MOVES = {
    "epoch_batch": ("rollout", "epoch_batch"),
    "agent_gate": ("gate", "agent_gate"),
    "experience": ("experience", "summary"),
    "resource_guard": ("filter", "resource_guard"),
    "jiuwenswarm_guard": ("filter", "jiuwenswarm_guard"),
    "continuous_session.mutator": ("optimize", "continuous_session_mutator"),
}
_SPLIT_OPERATORS = {
    "agentic": {
        "AgenticMutator": ("optimize", "agentic_mutator"),
        "AgenticDiagnoser": ("diagnose", "agentic_diagnoser"),
    },
    "native_agent": {
        "NativeDiagnose": ("diagnose", "native_agent"),
        "NativeOptimize": ("optimize", "native_agent"),
    },
    "resource_evolution": {
        "SkillFastDiagnose": ("diagnose", "resource_evolution"),
        "SkillFastOptimize": ("optimize", "resource_evolution"),
        "BoundedPatchOptimize": ("optimize", "resource_evolution"),
    },
    "component_evolution": {
        "ComponentDiagnose": ("diagnose", "component_rca"),
        "ComponentOptimize": ("optimize", "component_rca"),
    },
    "native_methods": {
        "MethodDiagnose": ("diagnose", "native_methods"),
        "MethodOptimize": ("optimize", "native_methods"),
        "HarnessOptimize": ("optimize", "native_methods"),
        "MiniAgentHarnessOptimize": ("optimize", "native_methods"),
        "HarnessGuard": ("filter", "harness_guard"),
    },
}


_LAYOUT_MODULES = {
    "library.ace.playbook": "library.operators._shared.ace.playbook",
    "library.operators._ace_playbook_format": "library.operators._shared.ace.playbook",
    "library.operators._domain_registry": "library.catalogs",
    "corsi.adapters.benchmarks.searchqa": "corsi.adapters.benchmarks.searchqa.benchmark",
    "corsi.adapters.benchmarks.aime": "corsi.adapters.benchmarks.aime.benchmark",
    "corsi.adapters.benchmarks.context_qa": "corsi.adapters.benchmarks.context_qa.grading",
    "corsi.adapters.benchmarks.fixed_benchmark": "corsi.adapters.benchmarks.fixed_dataset.benchmark",
    "corsi.adapters.benchmarks.cannbench": "corsi.adapters.benchmarks.cannbench.benchmark",
    "corsi.adapters.benchmarks.cannbench_product": "corsi.adapters.benchmarks.cannbench.product",
    "corsi.adapters.benchmarks.harness_smoke": "corsi.adapters.benchmarks.reference_answer",
    "corsi.adapters.targets.agent_target": "corsi.adapters.targets.harness.agent",
    "corsi.adapters.targets.broker_target": "corsi.adapters.targets.harness.broker",
    "corsi.adapters.targets.snapshot_harness": "corsi.adapters.targets.harness.legacy",
    "corsi.adapters.targets.cannforge_agent": "corsi.adapters.targets.cannbench.cannforge",
    "corsi.adapters.targets.cannbench_product": "corsi.adapters.targets.cannbench.product",
    "corsi.adapters.benchmarks.hotpotqa": "corsi.adapters.benchmarks.context_qa.hotpotqa",
    "corsi.adapters.benchmarks.musique": "corsi.adapters.benchmarks.context_qa.musique",
    "corsi.adapters.benchmarks.nq": "corsi.adapters.benchmarks.context_qa.nq",
    "corsi.adapters.benchmarks.triviaqa": "corsi.adapters.benchmarks.context_qa.triviaqa",
    "library.specialized.paper_artifact.target": "corsi.adapters.targets.paper",
    "library.specialized.paper_artifact.benchmark": "corsi.adapters.benchmarks.paper.benchmark",
    "library.specialized.paper_artifact.pairwise_evaluator": "corsi.adapters.benchmarks.paper.pairwise_evaluator",
    **{
        f"library.specialized.paper_artifact.{module}": f"library.operators.{stage}.paper"
        for module, stage in (
            ("diagnoser", "diagnose"),
            ("mutator", "optimize"),
            ("gate", "gate"),
        )
    },
}


def require_active_benchmark(reference):
    """Retired QA identities are readable in reports but cannot execute."""
    module = _LAYOUT_MODULES.get(reference["module"], reference["module"])
    if module == "corsi.adapters.benchmarks.ace_reflection":
        inner = reference.get("config", {}).get("benchmark")
        if isinstance(inner, dict) and isinstance(inner.get("module"), str):
            require_active_benchmark(inner)
    if (
        module.startswith("corsi.adapters.benchmarks.context_qa.")
        or module == "corsi.adapters.benchmarks.fixed_dataset.benchmark"
    ):
        from corsi.substrate.configuration import ConfigurationError

        raise ConfigurationError(
            "",
            "Historical QA benchmark retired. Resume with the CO-RSI version that created "
            "the run, or start a new run with local QA split files."
        )


def operator_module(module, name):
    if not isinstance(module, str) or not module.startswith(_ADAPTER_OPERATOR_PREFIX):
        return module
    old = module.removeprefix(_ADAPTER_OPERATOR_PREFIX)
    destination = _OPERATOR_MOVES.get(old) or _SPLIT_OPERATORS.get(old, {}).get(name)
    return "library.operators." + ".".join(destination) if destination else module


def aliases(value, names):
    from corsi.substrate.configuration import ConfigurationError

    result = deepcopy(value)
    if not isinstance(result, dict):
        return result
    for old, new in names.items():
        if old in result:
            if new in result:
                raise ConfigurationError(new, f"Conflicting old and new names: {old}, {new}")
            result[new] = result.pop(old)
    return result


def keyword_aliases(**names):
    """Keep dataclass storage/serialization canonical, with old keyword entry points."""

    def decorate(cls):
        original = cls.__init__

        @wraps(original)
        def initialize(self, *args, **kwargs):
            for old, new in names.items():
                if old in kwargs:
                    if new in kwargs:
                        raise TypeError(f"Conflicting old and new names: {old}, {new}")
                    kwargs[new] = kwargs.pop(old)
            return original(self, *args, **kwargs)

        cls.__init__ = initialize
        for old, new in names.items():
            setattr(cls, old, property(lambda self, field=new: getattr(self, field)))
        return cls

    return decorate


def reference(value):
    result = deepcopy(value)
    if isinstance(result, dict) and "module" in result:
        if (result["module"], result.get("name")) == ("corsi.adapters.benchmarks.harness_smoke", "HarnessSmoke"):
            result["name"] = "ReferenceAnswerBenchmark"
        module = _LAYOUT_MODULES.get(result["module"], result["module"])
        result["module"] = module
        if isinstance(result.get("name"), str):
            result["module"] = operator_module(module, result["name"])
    module = result.get("module", "") if isinstance(result, dict) else ""
    config = result.get("config") if isinstance(result, dict) else None
    if isinstance(config, dict):
        if module.startswith("corsi.adapters.benchmarks."):
            result["config"] = aliases(config, SPLITS)
        elif module.startswith("library.operators.") and module.rsplit(".", 1)[-1] in ("component_rca", "resource_evolution"):
            config = aliases(config, {"observable_components": "readonly_components"})
            if isinstance(config.get("policy"), dict):
                config["policy"] = aliases(config["policy"], {"observable_components": "readonly_components"})
            result["config"] = config
    return result


def worker_reference(value):
    """Convert retired Worker references before component loading."""
    module, name = value.get("module"), value.get("name")
    ahe = (module, name) in (
        ("corsi.adapters.workers.miniagent.ahe_client", "AHEMiniAgentClient"),
        ("corsi.adapters.workers.native.container", "ContainerAHEWorkerClient"),
    )
    if ahe or (module, name) in (
        ("corsi.adapters.workers.native.client", "AgentClient"),
        ("corsi.adapters.workers.native.client", "NativeAgentClient"),
        ("corsi.adapters.native_agent_client", "AgentClient"),
        ("corsi.adapters.native_agent_client", "NativeAgentClient"),
        ("corsi.adapters.workers.native.container", "ContainerWorkerClient"),
    ):
        value = dict(value, module="corsi.adapters.workers.client", name="AgentClient")
        if ahe:
            from corsi.adapters.shared.worker_options import ahe_edit_budgets

            options = value.get("config", {})
            if isinstance(options, dict):
                value["config"] = dict(options, **ahe_edit_budgets(options))
    return value


def recipe(value):
    result = aliases(value, {"surface": "scope"})
    if not isinstance(result, dict):
        return result
    if "scope" in result:
        result["scope"] = aliases(
            result["scope"], {"observable": "readonly", "protected": "no_access"}
        )
    flow = result.get("orchestrator", result)
    if isinstance(flow, dict) and isinstance(flow.get("operators"), dict):
        flow["operators"] = {k: reference(v) for k, v in flow["operators"].items()}
    if isinstance(flow, dict) and flow.get("use") == "rrsi":
        config = flow.get("config", {})
        if config.get("feedback_scope") == "gate_aggregates":
            config["feedback_scope"] = "val_aggregates"
    for section, field in (
        ("target", "adapter"),
        ("worker", "client"),
        ("evaluation", "benchmark"),
        ("evaluation", "pairwise"),
    ):
        owner = result.get(section)
        if isinstance(owner, dict) and isinstance(owner.get(field), dict):
            binding = reference(owner[field])
            owner[field] = worker_reference(binding) if section == "worker" else binding
    if isinstance(result.get("experience"), dict) and "operator" in result["experience"]:
        result["experience"]["operator"] = reference(result["experience"]["operator"])
        model = result["experience"].get("model")
        if isinstance(model, dict) and isinstance(model.get("client"), dict):
            model["client"] = worker_reference(reference(model["client"]))
    benchmark = result.get("evaluation", {}).get("benchmark")
    if isinstance(benchmark, dict) and isinstance(benchmark.get("config"), dict):
        benchmark["config"] = aliases(benchmark["config"], SPLITS)
    return result


def record(value):
    """Interpret legacy structured facts without editing bytes, IDs or digests."""
    if isinstance(value, list):
        return [record(v) for v in value]
    if not isinstance(value, dict):
        return value
    if "$map" in value:
        pairs = record(dict(value["$map"]))
        return {"$map": [[k, v] for k, v in pairs.items()]}
    opaque = {
        "public_input",
        "output",
        "raw_usage",
        "raw",
        "scores",
        "metrics",
        "metric_definitions",
        "files",
        "source",
        "grading",
        "execution",
    }

    def child(key, item):
        own_config = isinstance(item, dict) and (
            (
                "schema_version" in item
                and "target" in item
                and ("scope" in item or "surface" in item)
            )
            or ("implementation_id" in item and "operators" in item)
        )
        if key in opaque or (key == "config" and not own_config):
            return deepcopy(item)
        return record(item)

    result = {k: child(k, v) for k, v in value.items()}
    if "$type" in result:
        result["$type"] = {
            "SurfaceSpec": "ScopeSpec",
            "SurfaceView": "ScopeView",
        }.get(result["$type"], result["$type"])
        if result["$type"] == "ScopeSpec":
            result["fields"] = aliases(
                result["fields"],
                {"observable_globs": "readonly_globs", "protected_globs": "no_access_globs"},
            )
        if result["$type"] == "VersionSummary":
            result["fields"] = aliases(result["fields"], {"gate_score": "val_score"})
    if "schema_version" in result and ("surface" in result or "scope" in result):
        result = recipe(result)
    if "operators" in result and "implementation_id" in result:
        result = aliases(result, {"surface": "scope"})
        result["operators"] = {
            k: reference(v) for k, v in result["operators"].items()
        }
    if "path" in result and "parent_id" in result and "surface" in result:
        result = aliases(result, {"surface": "scope"})
    if "editable_components" in result:
        result = aliases(result, {"observable_components": "readonly_components"})
    if "editable_globs" in result:
        result = aliases(
            result, {"observable_globs": "readonly_globs", "protected_globs": "no_access_globs"}
        )
    if "split" in result:
        result["split"] = SPLITS.get(result["split"], result["split"])
    if "purpose" in result:
        result["purpose"] = SPLITS.get(result["purpose"], result["purpose"])
    if isinstance(result.get("module"), str):
        result = reference(result)
    return result


def experiment(value):
    result = recipe(value)
    if isinstance(result.get("benchmark"), dict) and "counts" in result["benchmark"]:
        result["benchmark"]["counts"] = aliases(result["benchmark"]["counts"], SPLITS)
    if isinstance(result.get("evolution"), dict):
        result["evolution"] = aliases(
            result["evolution"], {"observable_components": "readonly_components"}
        )
    return result


def normalize_legacy_jiuwen_bindings(experiment):
    """Translate empty rollout placeholders in old JiuwenSwarm QA Experiments."""
    agent = experiment.get("agent", {})
    benchmark = experiment.get("benchmark", {})
    flow = experiment.get("orchestrator")
    if (
        agent.get("backend") != "jiuwenswarm"
        or benchmark.get("name") not in ("searchqa", "hotpotqa")
        or experiment.get("training") is not None
        or not isinstance(flow, dict)
        or not isinstance(flow.get("operators"), dict)
    ):
        return
    operators = flow["operators"]
    rollout = operators.get("rollout")
    if not isinstance(rollout, dict):
        return
    legacy_rollout = dict(
        module="library.operators.rollout.epoch_batch", name="EpochBatchSampler"
    )
    if rollout not in (legacy_rollout, dict(legacy_rollout, config={})):
        return
    samplers = {
        ("ahe", "ahe"): "full_or_random_sampler",
        ("gepa", "population"): "gepa_minibatch_sampler",
        ("ace", "ace"): "ace_task_stream_sampler",
        ("opro", "batch"): "full_or_random_sampler",
    }
    strategy = (experiment.get("evolution") or {}).get("strategy")
    sampler = samplers.get((strategy, flow.get("use")))
    if sampler is None:
        return
    operators["rollout"] = {"use": sampler}
    if strategy != "ahe":
        return
    gate = operators.get("gate")
    legacy_gate = dict(
        module="library.operators.gate.ahe_attribution_gate", name="AHEAttributionGate"
    )
    fixed_gate = {"use": "ahe_attribution_gate"}
    if gate in (legacy_gate, dict(legacy_gate, config={}), fixed_gate, dict(fixed_gate, config={})):
        del operators["gate"]


def renamed_keywords(**names):
    """Compatibility for existing public function keyword parameters."""

    def decorate(function):
        @wraps(function)
        def call(*args, **kwargs):
            for old, new in names.items():
                if old in kwargs:
                    if new in kwargs:
                        raise TypeError(f"Conflicting old and new names: {old}, {new}")
                    kwargs[new] = kwargs.pop(old)
            return function(*args, **kwargs)

        return call

    return decorate


def dataset_manifest(value):
    """Normalize framework role keys, retaining the external source and file IDs."""
    result = deepcopy(value)
    if not isinstance(result, dict):
        return result
    for field in (
        "counts",
        "members",
        "native_roles",
        "eligible_counts",
        "excluded_family_ids",
        "excluded_duplicate_ids",
    ):
        if isinstance(result.get(field), dict):
            result[field] = aliases(result[field], SPLITS)
    return result


DATASET_FILES = {"gate.jsonl": "val.jsonl", "sealed.jsonl": "test.jsonl"}


def dataset_paths(manifest_path):
    """Use the exact declared predecessor filenames when resuming old inputs."""
    import json
    from pathlib import Path

    from corsi.substrate.storage._archive_storage import read_regular

    path = Path(manifest_path)
    original = json.loads(read_regular(path.parent, path.name))
    declared = original["sha256"]
    aliases(declared, DATASET_FILES)  # Reject ambiguous old/new declarations.
    previous = {new: old for old, new in DATASET_FILES.items()}
    return {
        split: str(
            path.parent
            / (split + ".jsonl" if split + ".jsonl" in declared else previous[split + ".jsonl"])
        )
        for split in ("train", "val", "test")
    }


def verify_dataset_contents(root, original, expected, files, label):
    """Compare the same membership/bytes under either declared role vocabulary."""
    from corsi.substrate.storage._archive_storage import read_regular

    interpreted = dataset_manifest(original)
    interpreted["sha256"] = aliases(interpreted["sha256"], DATASET_FILES)
    previous = {new: old for old, new in DATASET_FILES.items()}

    def filename(name):
        return name if name in original["sha256"] else previous[name]

    if interpreted != expected or any(
        read_regular(root, filename(name)) != payload for name, payload in files.items()
    ):
        raise ValueError(label + " dataset or manifest changed")
    return original

