# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""C-only configuration assembly for the existing A method implementations."""

import shutil

from corsi.substrate.configuration import fields, integer

NORMAL_ENDINGS = {
    "gepa": ("epoch_limit", "metric_budget", "attempt_limit"),
    "ace": ("stream_finished",),
    "ahe": ("max_steps", "target_score"),
    "opro": ("max_steps",),
}


METHOD_FLOWS = {"gepa": "population", "ace": "ace", "ahe": "ahe", "opro": "batch"}
METHODS = frozenset(METHOD_FLOWS)




def method_recipe(method, path=None, *, sources=None):
    """Read the method overlay used by both direct Recipe and Experiment authors."""
    import hashlib
    from importlib.resources import files
    from pathlib import Path

    import yaml

    from corsi.run.experiment import _Loader, _no_secrets

    resource = (
        Path(path) if path is not None else files("library").joinpath("recipes", method + ".yaml")
    )
    try:
        raw = resource.read_bytes()
        overlay = fields(yaml.load(raw, Loader=_Loader), {"loop": {}}, ("orchestrator",))
    except (OSError, yaml.YAMLError) as exc:
        raise ValueError(f"Cannot load method Recipe {resource}: {type(exc).__name__}") from exc
    _no_secrets(overlay)
    if overlay["orchestrator"]["use"] != METHOD_FLOWS[method]:
        raise ValueError(f"Recipe orchestrator.use does not match {method}")
    if sources is not None:
        sources.append(dict(path=str(resource), sha256=hashlib.sha256(raw).hexdigest()))
    return overlay


def configure(config, *, sources=None):
    """Resolve an Experiment's selected method before validating its bindings."""
    from corsi.adapters.benchmarks.pinned_data import full_pool
    from corsi.orchestration.assembly import operator_slots
    from corsi.run.experiment import _merge

    policy = config.get("evolution") or {}
    method = policy.get("strategy") if isinstance(policy, dict) else None
    if method not in METHODS:
        if "recipe" in config:
            raise ValueError("recipe requires a native method")
        return None
    if config.get("training") is not None:
        raise ValueError("Native methods require training: null")
    recipe_path = config.pop("recipe", None)
    template = method_recipe(method, recipe_path, sources=sources)
    definition = template["orchestrator"]
    use = definition["use"]
    override = fields(config.get("orchestrator", {}), dict(use=use, config={}, operators={}))
    if override["use"] not in ("default", use):
        raise ValueError(f"orchestrator.use conflicts with method Recipe {use}")
    roles, fixed = operator_slots(use)
    if not isinstance(override["operators"], dict):
        raise ValueError("orchestrator.operators must be a mapping")
    for stage in override["operators"]:
        if stage in fixed or stage not in roles:
            reason = (
                "fixed by this orchestrator"
                if stage in fixed
                else "not called by this orchestrator"
            )
            raise ValueError(f"orchestrator.operators.{stage}: {reason}")
    from corsi.orchestration.assembly import load

    flow_config = load(use).normalize_config(_merge(definition["config"], override["config"]))
    if method == "ace" and flow_config["mode"] != "offline":
        raise ValueError("Benchmark ACE requires offline mode")
    config["orchestrator"] = dict(use=use, config=flow_config, operators=override["operators"])
    optimize_override = override["operators"].get("optimize", {})
    if (
        method == "ahe"
        and recipe_path is None
        and isinstance(optimize_override, dict)
        and not optimize_override.keys() & {"use", "module", "name"}
    ):
        optimize = definition["operators"]["optimize"]
        optimize["use"] = "ahe_miniagent_mutator"
        del optimize["config"]["agent"], optimize["config"]["timeout"]
    if not isinstance(config.get("loop"), dict):
        raise ValueError("Native methods require a loop mapping")
    counts, loop = config["benchmark"]["counts"], config["loop"]
    if full_pool(counts):
        if loop.get("max_attempts") is None:
            raise ValueError("Full-pool methods require explicit loop.max_attempts")
        cap = {"gepa": "max_iterations", "ace": "max_steps"}.get(method)
        if cap and loop["max_attempts"] > 0 and flow_config.get(cap) is None:
            config["orchestrator"]["config"][cap] = loop["max_attempts"]
    if loop.get("max_attempts") is None:
        if method == "gepa":
            from library.orchestrators.gepa.config import budget

            _, _, iterations = budget(
                flow_config, counts["train"], counts["val"], config["evaluation"]["repetitions"]
            )
            loop["max_attempts"] = iterations or 10
        elif method == "ace":
            batches = (counts["train"] + flow_config["batch_size"] - 1) // flow_config["batch_size"]
            steps = flow_config["num_epochs"] * batches
            loop["max_attempts"] = 2 * min(steps, flow_config["max_steps"] or steps)
        else:
            loop["max_attempts"] = flow_config.get("max_steps", template["loop"].get("max_attempts", 1))
    if loop.get("stage_timeout") is None:
        loop.pop("stage_timeout", None)
    config["loop"] = _merge(template["loop"], loop)
    return definition["operators"]


def harness_adaptations(policy, *, instruction_file):
    """Provide resource settings for the standard bindings in the method Recipe."""
    method = policy["strategy"]
    if method == "ahe":
        return dict(
            diagnose=dict(config={}),
            optimize=dict(
                config=dict(optimization_object=dict(kind="harness"), objective=policy["objective"])
            ),
            filter=dict(
                module="library.operators.filter.harness_guard",
                name="HarnessGuard",
                config=dict(required_entries={instruction_file: True} if instruction_file else {}),
            ),
        )
    obj = dict(kind="instruction", paths=[instruction_file])
    diagnose = dict(
        components=dict(instruction=[instruction_file]),
        optimization_object=obj,
        history_enabled=method == "opro",
    )
    result = dict(
        diagnose=dict(config=diagnose),
        optimize=dict(config=dict(objective=policy["objective"], optimization_object=obj)),
    )
    if method == "opro":
        diagnose["max_evidence_chars"] = policy["max_evidence_chars"]
        result.update(
            filter=dict(use="syntax_check", config=dict(required_entries={instruction_file: True})),
            gate=dict(
                module="library.operators.gate.agent_gate",
                name="AgentGate",
                config=dict(
                    require_strict_improvement=True, minimum_retention=1.0, maximum_token_ratio=2.0
                ),
            ),
        )
    return result


def is_miniagent_editor(binding):
    return binding.get("use") == "ahe_miniagent_mutator" or (
        binding.get("module"),
        binding.get("name"),
    ) == ("library.operators.optimize.ahe_miniagent_mutator", "AHEMiniAgentMutator")


def preflight(config):
    if not config["loop"]["max_attempts"]:
        return
    optimize = config.get("orchestrator", {}).get("operators", {}).get("optimize", {})
    if is_miniagent_editor(optimize):
        from corsi.agents.miniagent import check_resources

        if check_resources():
            raise ValueError("Built-in MiniAgent resources are unavailable")
        return
    if optimize.get("use") != "ahe_agentic_mutator" and optimize.get("name") != "AHEAgenticMutator":
        return
    options = optimize["config"]
    if options.get("sandbox", {}).get("profile") == "container":
        # The Broker launches the command inside the selected image.
        return
    from corsi.adapters.workers.agentic.cli import COMMANDS

    agent = options["agent"]
    command = agent.get("command") or COMMANDS.get(agent.get("backend", "workswarm"))
    if not command or shutil.which(command) is None:
        raise ValueError(
            "AHE external Agent executable unavailable; configure orchestrator.operators.optimize.config.agent before running"
        )


def completed(report, config=None, *, recipe=None):
    if not report or report.get("complete_read") is False or not report.get("selected_version"):
        return False
    reason = report.get("reason")
    if reason in ("attempt_limit", "evaluation_only"):
        return True
    method = (config or {}).get("method") or ((config or {}).get("evolution") or {}).get("strategy")
    if recipe:
        flow = recipe.get("orchestrator", {}).get("use")
        method = {
            "population": "gepa",
            "ace": "ace",
            "ahe": "ahe",
            "batch": "opro",
            "flashrsi_gepa": "gepa",
            "flashrsi_opro": "opro",
            "flashrsi_ahe": "ahe",
        }.get(flow, method)
    return reason in NORMAL_ENDINGS.get(method, ())


def audit_eligible(report, config=None):
    if completed(report, config):
        return True
    return bool(
        report
        and report.get("complete_read") is not False
        and report.get("selected_version")
        and report.get("reason") == "deadline"
    )
