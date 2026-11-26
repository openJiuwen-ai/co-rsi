# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Pairing keys follow Task conditions and audited initial transfer resources."""

from types import SimpleNamespace

import pytest

from corsi.contracts.models import FileState
from corsi.reports import comparison as comparison
from tests.support.experiment_pair_conditions_fixtures import (
    config,
    finished,
    prepared,
    transfer_fixture,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "identity", ["same", "different_model", "different_provider", "missing", "multiple"]
)
def test_cli_complete_pair_checks_recorded_actual_model_identity(tmp_path, monkeypatch, identity):
    from tools import verify_experiment_pair as tool

    left, right = config(), config(attempts=1)
    baseline, candidate = (
        prepared(tmp_path / "baseline", left),
        prepared(tmp_path / "candidate", right),
    )
    reports = {baseline: finished(frozen=True), candidate: finished(0.75)}
    monkeypatch.setattr(tool, "final_report", lambda root, required: reports[root])

    def models(root, report):
        if root == candidate:
            return {
                "same": {("provider", "same")},
                "different_model": {("provider", "other")},
                "different_provider": {("other", "same")},
                "missing": set(),
                "multiple": {("provider", "same"), ("provider", "other")},
            }[identity]
        return {("provider", "same")}

    monkeypatch.setattr(comparison, "actual_target_models", models)

    def archived(root, _):
        files = comparison.tree(root.parent / "input/source")
        return SimpleNamespace(
            files={
                path: FileState(content, executable)
                for path, (content, executable) in files.items()
            }
        )

    monkeypatch.setattr(tool, "snapshot", archived)
    if identity == "same":
        proof = tool.verify(baseline, candidate, require_complete=True)
        assert proof["actual_model_verified"] and proof["comparison_ready"]
        assert proof["target_model"] == dict(provider="provider", model="same")
    else:
        with pytest.raises(ValueError, match="model identity|provider/model"):
            tool.verify(baseline, candidate, require_complete=True)


def test_cli_prepared_pair_marks_actual_model_unverified(tmp_path, monkeypatch):
    from tools import verify_experiment_pair as tool

    baseline = prepared(tmp_path / "baseline", config())
    candidate = prepared(tmp_path / "candidate", config(attempts=1))
    monkeypatch.setattr(tool, "final_report", lambda *_: None)
    monkeypatch.setattr(
        comparison,
        "actual_target_models",
        lambda *_: pytest.fail("prepared pair has no actual models"),
    )
    proof = tool.verify(baseline, candidate)
    assert proof["passed"] and not proof["actual_model_verified"] and not proof["comparison_ready"]
    assert proof["actual_model_status"] == "pending_completed_evaluations"


def test_cli_frozen_pair_checks_source_actual_model_too(tmp_path, monkeypatch):
    from tools import verify_experiment_pair as tool

    baseline, candidate, _, right, source_report, _ = transfer_fixture(tmp_path, monkeypatch)
    source_report["model"] = "other source model"
    reports = {baseline: finished(frozen=True), candidate: finished(0.75, frozen=True)}
    monkeypatch.setattr(tool, "final_report", lambda root, required: reports[root])
    monkeypatch.setattr(tool, "read_report", lambda _: source_report)
    monkeypatch.setattr(
        comparison, "actual_target_models", lambda root, report: {("provider", report["model"])}
    )
    with pytest.raises(ValueError, match="provider/model"):
        tool.verify(baseline, candidate, source_run=right["transfer_from"], require_complete=True)
