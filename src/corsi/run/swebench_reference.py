# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Prepare and freeze the DSH reference for a trace-comparison Experiment."""

import asyncio
import os
import re
import sys
from copy import deepcopy
from pathlib import Path

import yaml

from adapters.benchmarks.swebench.data import LITE_SOURCE
from corsi.substrate.process.supervision import ProcessRun
from corsi.views.publication import metadata, publish
from corsi.views.swebench_reference import read_historical_parent, read_reference

DIAGNOSE = ("library.domains.swebench.operators.diagnose.trace_comparison", "TraceComparisonDiagnose")
AHE_DIAGNOSE = ("library.domains.swebench.operators.diagnose.swebench_ahe", "SwebenchAHEDebugger")
BROKER_REFERENCES = ("broker_url_env", "broker_secret_file_env")


def _environment_name(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Z_][A-Z0-9_]*", value) is not None


def validate(config):
    """Check the reference declaration without preparing data or calling either model."""
    declaration = config.get("trace_reference")
    diagnose = config["orchestrator"]["operators"].get("diagnose", {})
    binding = (diagnose.get("module"), diagnose.get("name"))
    selected = binding in (DIAGNOSE, AHE_DIAGNOSE)
    if declaration is None and not selected:
        return
    source = config["agent"]["backend"] == "jiuwenswarm-source"
    if source and binding != AHE_DIAGNOSE:
        raise ValueError("Paired JiuwenSwarm source evolution requires SwebenchAHEDebugger")
    if binding == AHE_DIAGNOSE and (not source or config["orchestrator"].get("use") != "ahe"):
        raise ValueError("Paired AHE diagnosis requires the JiuwenSwarm source Target and AHE flow")
    benchmark = config["benchmark"]
    selection = benchmark.get("config", {})
    invalid_reference = "Trace comparison requires a SWE-bench Lite JiuwenSwarm evolution and managed reference"
    if not selected:
        raise ValueError(invalid_reference)
    if (
        benchmark.get("use") != "swebench"
        or selection.get("source") != LITE_SOURCE
        or not (selection.get("instances") or {}).get("train")
    ):
        raise ValueError(invalid_reference)
    if (
        config["agent"]["backend"] not in ("jiuwenswarm", "jiuwenswarm-source")
        or config["loop"]["max_attempts"] < 1
        or diagnose.get("config", {}).get("reference") is not None
    ):
        raise ValueError(invalid_reference)
    if isinstance(declaration, dict) and "archive_env" in declaration:
        if not source or set(declaration) != {"archive_env"} or not _environment_name(declaration["archive_env"]):
            raise ValueError("Expected a historical archive environment reference for JiuwenSwarm source")
        return
    required = {"target", "system_prompt"}
    if not isinstance(declaration, dict) or set(declaration) not in (
        required,
        required | set(BROKER_REFERENCES),
    ):
        raise ValueError("Expected a DSH Target and system prompt, with optional Broker environment references")
    for key in BROKER_REFERENCES:
        if key in declaration and not _environment_name(declaration[key]):
            raise ValueError("Invalid DSH environment variable name: " + key)
    if not isinstance(declaration["system_prompt"], str) or not declaration["system_prompt"].strip():
        raise ValueError("DSH reference requires a system prompt")
    from corsi.adapters.shared.harness_options import normalize_native

    normalize_native(dict(declaration["target"], backend="dsh"), Path.cwd())


def child_config(config):
    """Use the parent Train tasks as the DSH evaluation's sealed Test set."""
    declaration = config["trace_reference"]
    benchmark = deepcopy(config["benchmark"])
    selection = benchmark["config"]
    tasks = list(selection["instances"]["train"])
    selection["instances"] = dict(train=[], val=[], test=tasks)
    selection["counts"] = dict(train=0, val=0, test=len(tasks))
    loop = deepcopy(config["loop"])
    loop["max_attempts"] = 0
    loop.pop("candidate_train", None)
    loop.pop("stage_overrides", None)
    child = dict(
        schema_version=3,
        name="swebench-dsh-train-reference",
        mode="baseline",
        benchmark=benchmark,
        agent=dict(backend="dsh", target=deepcopy(declaration["target"])),
        system_prompt=declaration["system_prompt"],
        loop=loop,
        evaluation=deepcopy(config["evaluation"]),
        orchestrator=dict(use="evaluation", operators={}),
        training=None,
    )
    if "broker" in config:
        child["broker"] = deepcopy(config["broker"])
    stores = {
        name: deepcopy(value) for name, value in config.get("artifact_stores", {}).items() if "dataset_cache" in value
    }
    if stores:
        child["artifact_stores"] = stores
    return child


def broker_readiness(config):
    """Check the live reference Broker before allocating an Experiment directory."""
    declaration = config.get("trace_reference")
    if not declaration or "archive_env" in declaration:
        return []

    from corsi.adapters.shared.harness_options import normalize_native
    from corsi.agents.registry import harness
    from corsi.doctor import check
    from corsi.run.broker_environment import (
        check_external_budgets,
        external_client,
        gateway_policy,
        model_call_cap,
    )

    names = tuple(declaration[key] for key in BROKER_REFERENCES if key in declaration)
    try:
        options = normalize_native(dict(declaration["target"], backend="dsh"), Path.cwd())
        selected = [(options, harness("dsh"))]
        if not names:
            with model_call_cap(config.get("broker", {}).get("max_calls")):
                gateway_policy(selected)
            return [check("broker.dsh_reference", "pass", "Local DSH gateway configuration is valid")]
        client = external_client(names)
        if client is None:
            raise ValueError("Configure both " + " and ".join(names))
        check_external_budgets(client, selected)
    except (OSError, ValueError, RuntimeError) as exc:
        return [check("broker.dsh_reference", "fail", "DSH reference Broker is not ready", remediation=str(exc))]
    return [
        check(
            "broker.dsh_reference",
            "pass",
            "DSH reference Broker authenticated; Messages capability and call budget valid",
        )
    ]


async def _evaluate(command, *, environment, cwd, timeout, cancelled):
    process = ProcessRun()
    working = asyncio.create_task(
        process.execute(
            command,
            b"",
            cwd=cwd,
            env=environment,
            timeout=timeout,
            output_limit=256 * 1024,
        )
    )
    try:
        while not working.done():
            if cancelled():
                raise InterruptedError("DSH reference cancelled")
            await asyncio.wait((working,), timeout=0.25)
        await working
    finally:
        if not working.done():
            working.cancel()
            try:
                await working
            except asyncio.CancelledError:
                pass
    if process.state["returncode"] != 0 or process.cleanup_error:
        details = process.stderr.decode("utf-8", errors="replace").strip().splitlines()
        raise ValueError("DSH reference did not complete: " + (details[-1] if details else process.reason))


def prepare_reference(root, config, *, dataset_cache, offline, cancelled):
    """Run or resume the same child evaluation and bind a verified reference."""
    from corsi.run.broker_environment import BROKER_ENV
    from corsi.run.experiment import load_experiment

    declaration = config["trace_reference"]
    if "archive_env" in declaration:
        if cancelled():
            raise InterruptedError("Historical Train reference preparation cancelled")
        key = declaration["archive_env"]
        value = os.environ.get(key)
        if not value or not Path(value).is_absolute():
            raise ValueError(f"Historical Train reference requires an absolute directory in {key}")
        archive = Path(value).resolve(strict=True)
        tasks = config["benchmark"]["config"]["instances"]["train"]
        return dict(
            read_reference(archive / "dsh-reference", tasks, allow_subset=True),
            historical_parent=read_historical_parent(archive, tasks),
        )

    child = root / "dsh-reference"
    projection = child_config(config)
    config_path = root / "reports/dsh-reference.yaml"
    publish(root, "reports/dsh-reference.yaml", yaml.safe_dump(projection, sort_keys=False))
    expected = load_experiment(config_path)["config"]
    saved = child / "reports/experiment.json"
    if saved.is_file() and metadata(child)["experiment"]["config"] != expected:
        raise ValueError("Frozen DSH reference does not match the parent Train selection")
    tasks = projection["benchmark"]["config"]["instances"]["test"]
    if (child / "run/archive.jsonl").is_file():
        from corsi.views.reporting import read_report

        view = read_report(child / "run")
        if any(e["evaluation_id"] == "frozen-test" and e.get("complete") for e in view["evaluations"]):
            return read_reference(child, tasks)
    command = [sys.executable, "-m", "corsi", "evaluate", "--output", str(child), "--format", "json"]
    command += ["--resume"] if saved.is_file() else ["--config", str(config_path)]
    if offline:
        command.append("--offline")
    if dataset_cache is not None:
        command.extend(("--dataset-cache", str(Path(dataset_cache).resolve())))
    environment = dict(os.environ)
    for key, target in zip(BROKER_REFERENCES, BROKER_ENV, strict=True):
        name = declaration.get(key)
        if name is None:
            environment.pop(target, None)
        else:
            if not os.environ.get(name):
                raise ValueError("DSH reference requires environment variable " + name)
            environment[target] = os.environ[name]
    asyncio.run(
        _evaluate(
            command,
            environment=environment,
            cwd=Path.cwd(),
            timeout=projection["loop"]["total_timeout"] + 300,
            cancelled=cancelled,
        )
    )
    return read_reference(child, tasks)


def bind_reference(plan, reference, *, cancelled):
    """Publish the exact reference in the Recipe before declaring it prepared."""
    from corsi.kernel.recipe import normalize_recipe

    for definition in (plan["profile"], plan["recipe"]):
        diagnose = definition["orchestrator"]["operators"]["diagnose"]
        diagnose["config"]["reference"] = deepcopy(reference)
    plan["checked_recipe"] = normalize_recipe(plan["recipe"], base_dir=plan["base_dir"], cancelled=cancelled)
