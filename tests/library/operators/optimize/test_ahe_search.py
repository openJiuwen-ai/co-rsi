# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json
from types import SimpleNamespace

import pytest

from library.operators.gate.ahe_attribution_gate import verdicts
from library.operators.optimize.ahe_agentic_mutator import ManifestError, parse_manifest

pytestmark = pytest.mark.unit


def test_manifest_and_effects_match_categorical_flashrsi_semantics():
    value = dict(
        failure_evidence=[],
        root_cause="cause",
        targeted_fix="fix",
        predicted_impact=dict(fix_tasks=["a", "b"], risk_tasks=["c"]),
        changes=[
            dict(path="solver.py", fix_tasks=None),
            dict(path="new.py", fix_tasks=[], risk_tasks=[]),
        ],
    )
    manifest = parse_manifest(
        "<MANIFEST>" + json.dumps(value) + "</MANIFEST>", ["solver.py", "new.py"]
    )
    assert manifest["changes"][1]["predicted_fix_tasks"] == []
    report = verdicts(manifest, dict(a=0, b=0.3, c=1, d=1), dict(a=1, b=0.8, c=0, d=0))
    assert report["changes"][0]["verdict"] == "MIXED"
    assert report["changes"][0]["still_failed"] == ["b"]
    assert report["unattributed_regressions"] == ["d"]
    from library.operators.filter.ahe_manifest_guard import AHEManifestGuard

    manifest = parse_manifest(json.dumps(value), ["solver.py"])
    ctx = SimpleNamespace(config=dict(ahe_manifest=json.dumps(manifest)))
    assert (
        not AHEManifestGuard()
        .check(None, None, [SimpleNamespace(path="solver.py")], None, ctx)
        .accepted
    )
    with pytest.raises(ManifestError, match="valid JSON"):
        parse_manifest("invalid", ["solver.py"])


def test_delivery_preserves_changes_to_existing_runtime_files(tmp_path):
    from library.operators.optimize.ahe_agentic_mutator import AHEAgenticMutator

    mutator = AHEAgenticMutator.__new__(AHEAgenticMutator)
    mutator.config = dict(max_log_bytes=10000)
    before = {"logs/owned.log": b"original"}
    after = {"logs/owned.log": b"changed", "logs/generated.log": b"new"}
    manifest = dict(
        failure_evidence=[],
        root_cause="cause",
        targeted_fix="fix",
        changes=[dict(path="logs/owned.log")],
    )
    (tmp_path / "last-message.txt").write_text(json.dumps(manifest))
    records = {}
    ctx = SimpleNamespace(record=lambda key, value: records.update({key: value}))
    candidate = SimpleNamespace(access=lambda path: "editable")
    assert mutator.prepare_delivery(candidate, before, after, tmp_path, tmp_path / "log", ctx) == {
        "logs/owned.log": b"changed"
    }
    assert records["ahe-manifest"]["changes"][0]["path"] == "logs/owned.log"
