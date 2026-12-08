# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Selected snapshot resource export, with fixed-harness compatibility checks."""

import hashlib
import json
from pathlib import Path

import yaml

from corsi.agents.components import component_for, component_names, read_yaml, snapshot_rules
from corsi.substrate.storage._archive_storage import read_regular
from corsi.substrate.storage.archive import Archive
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from corsi.views.reading_view import read_report, reading_directory, scoped_reading


def _method_id(strategy):
    return "component" if strategy == "component_rca" else strategy


def _recipe_method(recipe):
    """Identify known orchestration plus operator wiring, never a directory name."""
    from corsi.compatibility import recipe as canonical_recipe

    recipe = canonical_recipe(recipe)
    flow = recipe.get("orchestrator", {})
    if not isinstance(flow, dict) or not isinstance(flow.get("operators"), dict):
        raise ValueError("Source Recipe method wiring is missing")
    use = flow.get("use")
    methods = set()
    for binding in flow.get("operators", {}).values():
        if not isinstance(binding, dict):
            continue
        from corsi.compatibility import reference

        binding = reference(binding)
        module, name, config = binding.get("module"), binding.get("name"), binding.get("config", {})
        if not isinstance(config, dict):
            raise ValueError("Source operator configuration is invalid")
        if module in (
            "library.common.operators.diagnose.native_methods",
            "library.common.operators.optimize.native_methods",
        ):
            if name in (
                "MethodDiagnose",
                "MethodOptimize",
                "InstructionEvidence",
                "InstructionProposal",
            ):
                if config.get("method") in ("gepa", "ace", "opro", "ahe"):
                    methods.add(config["method"])
            elif name in ("LiteAgentHarnessOptimize", "HarnessOptimize"):
                methods.add("ahe")
        elif module in (
            "library.common.operators.diagnose.component_rca",
            "library.common.operators.optimize.component_rca",
        ) and name in ("ComponentDiagnose", "ComponentOptimize"):
            if config.get("policy", {}).get("strategy") == "component_rca":
                methods.add("component")
        else:
            known = {
                "library.operators.diagnose.opro_history_diagnoser": (
                    "OPROHistoryDiagnoser",
                    "opro",
                ),
                "library.operators.optimize.opro_instruction_mutator": (
                    "OPROInstructionMutator",
                    "opro",
                ),
                "library.algorithms.gepa.operators.diagnose.gepa_reflection_diagnoser": (
                    "GEPAReflectionDiagnoser",
                    "gepa",
                ),
                "library.algorithms.gepa.operators.optimize.gepa_instruction_mutator": (
                    "GEPAInstructionMutator",
                    "gepa",
                ),
                "library.algorithms.ace.operators.diagnose.ace_playbook_reflector": (
                    "ACEPlaybookReflector",
                    "ace",
                ),
                "library.algorithms.ace.operators.optimize.ace_playbook_updater": (
                    "ACEPlaybookUpdater",
                    "ace",
                ),
                "library.algorithms.opro.operators.diagnose.opro_history_diagnoser": (
                    "OPROHistoryDiagnoser",
                    "opro",
                ),
                "library.algorithms.opro.operators.optimize.opro_text": (
                    "OPROTextOptimizer",
                    "opro",
                ),
                "library.algorithms.ahe.operators.diagnose.ahe_debugger": ("AHEDebugger", "ahe"),
                "library.algorithms.ahe.operators.optimize.ahe_agentic_mutator": (
                    "AHEAgenticMutator",
                    "ahe",
                ),
                "library.algorithms.ahe.operators.optimize.ahe_liteagent_mutator": (
                    "AHELiteAgentMutator",
                    "ahe",
                ),
            }
            if module in known and name == known[module][0]:
                methods.add(known[module][1])
    if len(methods) != 1:
        raise ValueError("Source Recipe method is ambiguous or unsupported")
    method = next(iter(methods))
    allowed = dict(
        gepa={"population", "benchmark_gepa", "flashrsi_gepa"},
        ace={"ace"},
        opro={"opro", "batch", "benchmark_opro", "flashrsi_opro"},
        ahe={"ahe", "benchmark_ahe", "flashrsi_ahe"},
        component={"default"},
    )
    if use not in allowed[method]:
        raise ValueError("Source Recipe orchestration and operators disagree on the method")
    return method


def source_method(directory, recipe, *, expected=None):
    """Cross-check the frozen experiment with its archived executable Recipe.

    V1 transfers retain their previous acceptance semantics. V2 callers require
    a recognized method and reject a missing, inconsistent or mismatched proof.
    """
    strict = expected is not None
    try:
        attempts = (recipe.get("loop") or {}).get("max_attempts", 0)
        if strict and (type(attempts) is not int or attempts <= 0):
            raise ValueError("Transfer source Recipe has no evolution attempts")
        actual = _recipe_method(recipe)
        experiment_root = Path(directory).resolve().parent
        path = experiment_root / "reports/experiment.json"
        if path.exists():
            meta = json.loads(read_regular(experiment_root, "reports/experiment.json"))
            if (
                not isinstance(meta, dict)
                or meta.get("layout") != "corsi.experiment.v1"
                or meta.get("schema_version") != 1
            ):
                raise ValueError("Source experiment metadata is invalid")
            recorded = meta["experiment"]
            if not isinstance(recorded, dict):
                raise ValueError("Source experiment metadata is invalid")
            raw = read_regular(experiment_root, "reports/experiment.yaml")
            if len(raw) > 1024 * 1024:
                raise ValueError("Source frozen experiment exceeds size limit")
            config = read_yaml(raw)
            if not isinstance(config, dict) or config.get("schema_version") not in (1, 3) or "extends" in config:
                raise ValueError("Source experiment must have a frozen flat configuration")
            if recorded.get("schema_version") == 2:
                from corsi.run.experiment_composition import verify_frozen

                verify_frozen(recorded, config)
                declared = recorded["composition"]["method_id"]
                if recorded["composition"]["mode"] != "evolution":
                    raise ValueError("Transfer source is not an evolution experiment")
            else:
                encoded = json.dumps(config, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
                if recorded.get("config") != config or hashlib.sha256(encoded).hexdigest() != recorded.get("sha256"):
                    raise ValueError("Source frozen experiment identity changed")
                declared = _method_id((config.get("evolution") or {}).get("strategy"))
            attempts = (config.get("loop") or {}).get("max_attempts", 0)
            if type(attempts) is not int or attempts <= 0:
                raise ValueError("Transfer source is not an evolution experiment")
            strategy = _method_id((config.get("evolution") or {}).get("strategy"))
            if declared != actual or strategy != actual:
                raise ValueError("Source experiment strategy and archived Recipe method disagree")
        if expected is not None and actual != expected:
            raise ValueError("Transfer source method differs from the selected method: " + str(expected))
        return actual
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as error:
        if strict:
            if isinstance(error, yaml.YAMLError):
                raise ValueError("Source frozen experiment proof is invalid") from None
            raise
        return None


@scoped_reading
def selected_resources(directory, requested, *, expected_method=None):
    report = read_report(directory)
    if not report["complete_read"] or not report["selected_version"]:
        raise ValueError("Frozen transfer requires a completed, readable source run")
    read_root = reading_directory(directory, sequence=report.get("sequence"))
    store = SnapshotStore(read_root, FileRules(lambda _: True, "resource transfer"), create=False)
    selected, root = store.load(report["selected_version"]), store.load(report["root_id"])
    declarations = snapshot_rules(root.files)
    component_names(requested, "transfer_resources", declarations=declarations)

    def classify(path):
        return component_for(path, declarations)

    changed = {
        path for path in set(root.files) | set(selected.files) if root.files.get(path) != selected.files.get(path)
    }
    if any(classify(path) not in requested for path in changed):
        raise ValueError("Transfer omits evolved resources or source changed fixed harness files")
    files = {path: state for path, state in selected.files.items() if classify(path) in requested}
    archive = Archive(read_root, report["run_id"], snapshots={report["run_id"]: store}, read_only=True)
    identity = None
    for row in archive.query(kind="runtime_recorded"):
        event = row["event"]
        if event.get("metadata", {}).get("key") == "recipe:identity":
            identity = json.loads(read_regular(Path(directory), event["artifacts"][0]["path"]))
    if identity is None:
        raise ValueError("Missing source runtime identity")
    from corsi.run.native_methods import completed

    if not completed(report, recipe=identity["config"]) or report["reason"] == "evaluation_only":
        raise ValueError("Frozen transfer requires a completed, readable source run")
    method = source_method(directory, identity["config"], expected=expected_method)
    provenance = dict(
        source_run_id=report["run_id"],
        selected_version=selected.snapshot_id,
        root_id=root.snapshot_id,
        source_run=str(Path(directory).resolve()),
        resources=requested,
        files={
            path: dict(sha256=hashlib.sha256(state.content).hexdigest(), executable=state.executable)
            for path, state in sorted(files.items())
        },
        removed=sorted(path for path in root.files if classify(path) in requested and path not in files),
        target_adapter=identity["config"]["target"]["adapter"],
    )
    if method is not None:
        provenance["source_method"] = method
    return provenance, files, dict(root.files)


def rebase_source_export(files, source_root, removed, backend):
    """Translate a frozen source export without changing archived provenance."""
    from corsi.agents.project_source import SOURCE_BACKENDS, current_source_path
    from corsi.contracts.models import FileState

    if backend not in SOURCE_BACKENDS or "components.yaml" not in source_root:
        return files, source_root, removed
    rules = snapshot_rules(source_root)
    old_code = rules.get("code", [])
    new_code = [current_source_path(path, backend) for path in old_code]
    if old_code == new_code:
        return files, source_root, removed

    def rebase(tree):
        mapped = {current_source_path(path, backend): state for path, state in tree.items()}
        if len(mapped) != len(tree):
            raise ValueError("Archived source paths collide with destination source paths")
        return mapped

    rebased_root = rebase(source_root)
    rebased_root["components.yaml"] = FileState(
        yaml.safe_dump(dict(rules, code=new_code), sort_keys=True).encode(),
        source_root["components.yaml"].executable,
    )
    rebased_files = rebase(files)
    if "components.yaml" in rebased_files:
        if rebased_files["components.yaml"] != source_root["components.yaml"]:
            raise ValueError("Archived candidate changed its fixed component declaration")
        rebased_files["components.yaml"] = rebased_root["components.yaml"]
    return rebased_files, rebased_root, [current_source_path(path, backend) for path in removed]


def install_resources(destination, files, source_root, requested):
    destination = Path(destination)
    declarations = snapshot_rules(source_root) if "components.yaml" in source_root else None

    def classify(path):
        return component_for(path, declarations)

    target = {path.relative_to(destination).as_posix(): path for path in destination.rglob("*") if path.is_file()}
    fixed = {path for path in set(source_root) | set(target) if classify(path) not in requested}
    for path in fixed:
        state, current = source_root.get(path), target.get(path)
        if state is None or current is None or current.read_bytes() != state.content:
            raise ValueError("Frozen transfer requires identical fixed harness resources: " + path)
        if bool(current.stat().st_mode & 0o111) != state.executable:
            raise ValueError("Fixed harness executable flag differs: " + path)
    # Remove only individual registered resource files; no recursive filesystem deletion.
    for path, current in target.items():
        if classify(path) in requested:
            current.unlink()
    for path, state in files.items():
        current = destination / path
        current.parent.mkdir(parents=True, exist_ok=True)
        current.write_bytes(state.content)
        current.chmod(0o755 if state.executable else 0o644)
