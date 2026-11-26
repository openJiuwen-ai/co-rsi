# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared read-only checks for paired experiment inputs."""

from pathlib import Path

import yaml

from corsi.views.reading_view import scoped_reading
from corsi.substrate.storage._archive_storage import read_regular


def require(condition, message):
    if not condition:
        raise ValueError(message)


def tree(directory):
    root = Path(directory)
    result = {}
    for path in root.rglob("*"):
        require(not path.is_symlink(), "Resource symlinks are not supported")
        if path.is_file():
            result[path.relative_to(root).as_posix()] = (
                read_regular(root, path.relative_to(root).as_posix()),
                bool(path.stat().st_mode & 0o111),
            )
    require(result, "Missing resource tree")
    return result


def states(files):
    return {name: (state.content, state.executable) for name, state in files.items()}


def snapshot(directory, version):
    from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore

    return SnapshotStore(
        Path(directory), FileRules(lambda _: True, "offline pair audit"), create=False
    ).load(version)


def prepared_target(root):
    from corsi.run.experiment import _target_reference

    target = yaml.safe_load(read_regular(root, "input/recipe.yaml"))["target"]
    adapter = target["adapter"]
    adapter["module"], adapter["name"] = _target_reference(adapter)
    return target


def dataset_member_paths(root, counts):
    """Interpret declared split filenames without rewriting frozen input bytes."""
    from corsi.compatibility import DATASET_FILES, SPLITS, aliases
    from corsi.substrate.json_io import load_json_strict

    root = Path(root)
    counts = aliases(counts, SPLITS)
    require(
        isinstance(counts, dict) and set(counts) == {"train", "val", "test"},
        "Frozen dataset counts must declare Train/Validation/Test",
    )
    manifest = load_json_strict(read_regular(root, "input/dataset/manifest.json"))
    require(isinstance(manifest, dict), "Frozen dataset manifest must be a mapping")
    fields = [name for name in ("sha256", "files_sha256") if name in manifest]
    require(len(fields) == 1, "Frozen dataset must have one file checksum declaration")
    declared = manifest[fields[0]]
    require(isinstance(declared, dict), "Frozen dataset file checksums must be a mapping")
    aliases(
        declared, DATASET_FILES
    )  # Reject ambiguous old/new declarations, including empty roles.
    previous = {current: old for old, current in DATASET_FILES.items()}
    paths = {}
    for role, count in counts.items():
        current = role + ".jsonl"
        legacy = previous.get(current, current)
        names = {current, legacy}
        if count == 0:
            require(
                not names & declared.keys()
                and not any((root / "input/dataset" / name).exists() for name in names),
                "Test-only paired inputs contain invented members: " + role,
            )
            continue
        filename = current if current in declared else legacy
        require(filename in declared, "Frozen dataset has no declared members: " + role)
        paths[role] = "input/dataset/" + filename
    return paths


@scoped_reading
def actual_target_models(directory, report):
    """Read actual model identities from trusted metering, never environment names."""
    if not report or not report.get("run_id") or not report.get("complete_read"):
        return set()
    from corsi.substrate.metering.llm_meter import UsageRecorder
    from corsi.substrate.storage.archive import Archive
    from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore

    root = Path(directory)
    run = root if (root / "archive.jsonl").is_file() else root / "run"
    from corsi.views.reading_view import reading_directory

    run = reading_directory(run, sequence=report.get("sequence"))
    store = SnapshotStore(run, FileRules(lambda _: True, "model identity reading"), create=False)
    archive = Archive(run, report["run_id"], snapshots={report["run_id"]: store}, read_only=True)
    facts = UsageRecorder(archive).facts()
    return {
        (fact.get("provider"), fact.get("model"))
        for fact in facts
        if fact["context"]["purpose"] == "target_usage"
        and fact.get("provider")
        and fact.get("model")
    }


def check_actual_models(experiments, *, reader=None):
    reader = actual_target_models if reader is None else reader
    identities = [reader(directory, report) for directory, report in experiments]
    require(
        identities and all(len(models) == 1 for models in identities),
        "Actual Task model identity is missing or nonunique; comparison is unverified",
    )
    require(
        all(models == identities[0] for models in identities[1:]),
        "Actual Task provider/model differs between baseline, candidate or transfer source",
    )
    provider, model = next(iter(identities[0]))
    return dict(actual_model_verified=True, target_model=dict(provider=provider, model=model))


def transfer_inputs(candidate, config, *, source_run=None):
    """Revalidate a frozen transfer's source and bytes; stored audits are not authority."""
    import json

    from corsi.adapters.shared.native_options import normalize_native
    from corsi.run.experiment import _target_reference
    from corsi.run.resource_transfer import selected_resources

    require(
        config.get("transfer_from") and config["loop"]["max_attempts"] == 0,
        "Frozen target must have transfer source and zero attempts",
    )
    declared = Path(config["transfer_from"]).resolve()
    source = declared if source_run is None else Path(source_run).resolve()
    require(
        source == declared, "Explicit source run differs from the frozen transfer configuration"
    )
    provenance, _, initial = selected_resources(source, config.get("transfer_resources", []))
    adapter = prepared_target(candidate)["adapter"]
    require(
        _target_reference(adapter) == _target_reference(provenance["target_adapter"])
        and normalize_native(adapter["config"], Path(candidate) / "input")
        == provenance["target_adapter"]["config"],
        "Target adapter/model/budget differs from source",
    )
    chosen = snapshot(source, provenance["selected_version"])
    require(
        tree(Path(candidate) / "input/source") == states(chosen.files),
        "Transferred resources differ from source selected snapshot",
    )
    recorded = json.loads(read_regular(candidate, "input/transfer-provenance.json"))
    for key in ("source_run_id", "root_id", "selected_version", "resources", "files", "removed"):
        require(recorded[key] == provenance[key], "Transfer provenance differs: " + key)
    return provenance, states(initial), source


def check_inputs(baseline, candidate):
    from corsi.views.publication import execution_config, metadata, root_path

    baseline, candidate = root_path(baseline), root_path(candidate)
    configs = [execution_config(metadata(p)) for p in (baseline, candidate)]
    left, right = configs
    require(
        left["loop"]["max_attempts"] == 0 and not left.get("transfer_from"),
        "Baseline must use initial resources and zero attempts",
    )
    # A zero-search baseline is reusable across optimization methods. Worker,
    # search operators and training budgets do not execute in that condition.
    agents = [{k: v for k, v in c["agent"].items() if k != "worker"} for c in configs]
    require(agents[0] == agents[1], "Paired configuration differs: agent")
    for key in ("benchmark", "evaluation", "system_prompt"):
        require(left.get(key) == right.get(key), "Paired configuration differs: " + key)
    require(
        left["loop"].get("run_seed") == right["loop"].get("run_seed"), "Paired run seeds differ"
    )
    members = [
        dataset_member_paths(root, config["benchmark"]["counts"])
        for root, config in zip((baseline, candidate), configs, strict=True)
    ]
    require(members[0].keys() == members[1].keys(), "Paired dataset roles differ")
    for role in members[0]:
        require(
            read_regular(baseline, members[0][role]) == read_regular(candidate, members[1][role]),
            "Paired members differ: " + role,
        )
    require(
        prepared_target(baseline) == prepared_target(candidate), "Prepared Task adapters differ"
    )
    return configs, tree(baseline / "input/source"), tree(candidate / "input/source")
