# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared test components for experiment pair conditions fixtures."""

import hashlib
import json
from copy import deepcopy
from types import SimpleNamespace

import yaml

from corsi.contracts.models import FileState
from corsi.reports import catalog as catalog
from corsi.reports import comparison as comparison
from corsi.reports.publication import LAYOUT


def config(tokens=16384, *, name="example", attempts=0, sealed_only=False):
    return dict(
        name=name,
        agent=dict(
            backend="miniagent",
            resources="fixed",
            target=dict(
                model_env="MODEL_NAME",
                max_tokens=tokens,
                max_turns=10,
                timeout=300 if tokens == 16384 else 600,
            ),
            worker=dict(model_env="WORKER_MODEL_NAME"),
        ),
        benchmark=dict(
            name="nq" if sealed_only else "searchqa",
            source="unit",
            scoring="text_em_f1",
            counts=dict(train=0 if sealed_only else 1, val=0 if sealed_only else 1, test=1),
        ),
        evaluation=dict(repetitions=1),
        system_prompt="initial instruction",
        loop=dict(max_attempts=attempts, run_seed=42),
    )


def prepared(root, value, *, resources=None, legacy_files=False, manifest_key="sha256"):
    (root / "reports").mkdir(parents=True)
    (root / "input/source").mkdir(parents=True)
    (root / "input/dataset").mkdir()
    for path, content in (resources or {"prompts/system.md": b"initial"}).items():
        file = root / "input/source" / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content)
    from corsi.compatibility import SPLITS

    checksums = {}
    legacy_names = dict(val="gate", test="sealed")
    for role, count in value["benchmark"]["counts"].items():
        role = SPLITS.get(role, role)
        if count:
            filename = (legacy_names.get(role, role) if legacy_files else role) + ".jsonl"
            content = (role + "-same-members").encode()
            (root / "input/dataset" / filename).write_bytes(content)
            checksums[filename] = hashlib.sha256(content).hexdigest()
    (root / "input/dataset/manifest.json").write_text(
        json.dumps({manifest_key: checksums}), encoding="utf-8"
    )
    recipe = dict(
        target=dict(
            source="source",
            adapter=dict(
                module="corsi.adapters.targets.harness.legacy",
                name="SnapshotHarness",
                config=dict(value["agent"]["target"], backend="miniagent"),
            ),
        )
    )
    (root / "input/recipe.yaml").write_text(yaml.safe_dump(recipe), encoding="utf-8")
    metadata = dict(schema_version=1, layout=LAYOUT, experiment=dict(config=value))
    (root / "reports/experiment.json").write_text(json.dumps(metadata), encoding="utf-8")
    return root


def finished(value=0.5, *, frozen=False, model="same", root="root"):
    return dict(
        run_id="unit",
        complete_read=True,
        status="stopped",
        model=model,
        mode="frozen_evaluation" if frozen else "evolution",
        reason="evaluation_only" if frozen else "attempt_limit",
        root_id=root,
        selected_version=root if frozen else "selected",
        attempts=[],
        usage={},
        evaluations=[
            dict(
                split="test",
                complete=True,
                coverage=1,
                snapshot_id=root if frozen else "selected",
                metrics=dict(correct=value),
                valid=1,
                planned=1,
                failure_scored=0,
                denominator=1,
            )
        ],
    )


def identities(monkeypatch):
    monkeypatch.setattr(
        catalog,
        "target_models",
        lambda path, report: {("provider", report["model"])} if report else set(),
    )
    monkeypatch.setattr(catalog, "check_archived_root", lambda *_: None)


def transfer_fixture(tmp_path, monkeypatch):
    identities(monkeypatch)
    left = config(32768, sealed_only=True)
    right = deepcopy(left)
    source = tmp_path / "source/run"
    right.update(transfer_from=str(source), transfer_resources=["prompt"])
    baseline = prepared(tmp_path / "baseline", left)
    candidate = prepared(tmp_path / "transfer", right, resources={"prompts/system.md": b"evolved"})
    from corsi.adapters.shared.native_options import normalize_native

    adapter = yaml.safe_load((candidate / "input/recipe.yaml").read_text())["target"]["adapter"]
    adapter["config"] = normalize_native(adapter["config"], candidate / "input")
    initial = {"prompts/system.md": FileState(b"initial", False)}
    selected = {"prompts/system.md": FileState(b"evolved", False)}
    proof = dict(
        source_run_id="source",
        root_id="initial",
        selected_version="chosen",
        resources=["prompt"],
        files={"prompts/system.md": dict(sha256="known", executable=False)},
        removed=[],
        target_adapter=adapter,
    )
    (candidate / "input/transfer-provenance.json").write_text(json.dumps(proof))
    from corsi.run import resource_transfer

    monkeypatch.setattr(
        resource_transfer, "selected_resources", lambda *_: (proof, selected, initial)
    )
    monkeypatch.setattr(comparison, "snapshot", lambda *_: SimpleNamespace(files=selected))
    source_report = finished(0.5)
    from corsi.substrate import reporting

    monkeypatch.setattr(reporting, "read_report", lambda _: source_report)
    return baseline, candidate, left, right, source_report, proof
