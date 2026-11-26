# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Pairing keys follow Task conditions and audited initial transfer resources."""

import json
from copy import deepcopy

import pytest
import yaml

from corsi.reports import catalog as catalog
from corsi.reports import comparison as comparison
from tests.support.experiment_pair_conditions_fixtures import (
    config,
    finished,
    identities,
    prepared,
    transfer_fixture,
)

pytestmark = pytest.mark.unit


def test_two_output_budgets_find_their_own_baseline(tmp_path, monkeypatch):
    identities(monkeypatch)
    records = []
    for tokens in (16384, 32768):
        for kind, attempts in (("baseline", 0), ("evolution", 1)):
            value = config(tokens, name=f"{kind}-{tokens}", attempts=attempts)
            root = prepared(tmp_path / value["name"], value)
            records.append(
                (root, value, finished(0.5 if not attempts else 0.75, frozen=not attempts), None)
            )
    text, proofs = catalog._page(tmp_path, records, [], [])
    assert len(proofs) == 2 and all(p["passed"] for p in proofs)
    assert {(p["baseline"], p["candidate"]) for p in proofs} == {
        ("baseline-16384", "evolution-16384"),
        ("baseline-32768", "evolution-32768"),
    }
    assert "基线不唯一" not in text


@pytest.mark.parametrize("change", ["resources", "members", "scoring", "model", "prepared_target"])
def test_conditions_do_not_merge_distinct_execution_inputs(tmp_path, monkeypatch, change):
    identities(monkeypatch)
    left, right = config(), config(attempts=1)
    baseline, candidate = (
        prepared(tmp_path / "baseline", left),
        prepared(tmp_path / "candidate", right),
    )
    a, b = finished(frozen=True), finished(0.75)
    if change == "resources":
        (candidate / "input/source/prompts/system.md").write_bytes(b"other initial")
    elif change == "members":
        (candidate / "input/dataset/test.jsonl").write_bytes(b"different members")
    elif change == "scoring":
        right["benchmark"]["scoring"] = "skillopt_hard_f1"
    elif change == "model":
        b["model"] = "different"
    else:
        recipe = yaml.safe_load((candidate / "input/recipe.yaml").read_text())
        recipe["target"]["adapter"]["config"]["max_tokens"] = 7
        (candidate / "input/recipe.yaml").write_text(yaml.safe_dump(recipe))
        assert catalog.pair_condition(baseline, left, a) != catalog.pair_condition(
            candidate, right, b
        )
        result = catalog.compare(baseline, candidate, {baseline: a, candidate: b})
        assert not result["passed"] and "delta_percentage_points" not in result
        return
    assert catalog.pair_condition(baseline, left, a) != catalog.pair_condition(candidate, right, b)


def test_sealed_only_comparison_skips_only_both_missing_zero_splits(tmp_path):
    left, right = config(sealed_only=True), config(sealed_only=True)
    baseline, candidate = (
        prepared(tmp_path / "baseline", left),
        prepared(tmp_path / "candidate", right),
    )
    assert (
        comparison.check_inputs(baseline, candidate)[1]
        == comparison.check_inputs(baseline, candidate)[2]
    )
    (candidate / "input/dataset/train.jsonl").write_bytes(b"invented")
    with pytest.raises(ValueError, match="invented"):
        comparison.check_inputs(baseline, candidate)


def test_frozen_transfer_groups_with_audited_source_initial_resources(tmp_path, monkeypatch):
    baseline, candidate, left, right, _, _ = transfer_fixture(tmp_path, monkeypatch)
    a, b = finished(frozen=True), finished(0.75, frozen=True)
    assert catalog.pair_condition(baseline, left, a) == catalog.pair_condition(candidate, right, b)
    assert comparison.tree(baseline / "input/source") != comparison.tree(candidate / "input/source")
    records = [(baseline, left, a, None), (candidate, right, b, None)]
    _, proofs = catalog._page(tmp_path, records, [], [])
    assert len(proofs) == 1 and proofs[0]["passed"] and proofs[0]["mode"] == "frozen_transfer"


@pytest.mark.parametrize(
    "change", ["source_model", "provenance", "source_unavailable", "incomplete", "val"]
)
def test_frozen_transfer_without_fresh_complete_evidence_has_no_gain(tmp_path, monkeypatch, change):
    baseline, candidate, left, right, source_report, proof = transfer_fixture(tmp_path, monkeypatch)
    a, b = finished(frozen=True), finished(0.75, frozen=True)
    if change == "source_model":
        source_report["model"] = "changed source model"
    elif change == "provenance":
        recorded = dict(proof, selected_version="stale")
        (candidate / "input/transfer-provenance.json").write_text(json.dumps(recorded))
    elif change == "source_unavailable":
        from corsi.run import resource_transfer

        def unavailable(*_):
            raise ValueError("source unavailable")

        monkeypatch.setattr(resource_transfer, "selected_resources", unavailable)
        (candidate / "reports/pair-audit.json").write_text('{"passed":true}')
    elif change == "incomplete":
        b["evaluations"][0]["complete"] = False
    else:
        b["evaluations"].append(dict(split="val"))
    result = catalog.compare(baseline, candidate, {baseline: a, candidate: b})
    assert not result["passed"] and "delta_percentage_points" not in result


@pytest.mark.parametrize("manifest_key", ["sha256", "files_sha256"])
@pytest.mark.parametrize("test_only", [False, True])
def test_legacy_member_names_pair_with_canonical_names_without_rewriting_bytes(
    tmp_path, monkeypatch, manifest_key, test_only
):
    identities(monkeypatch)
    canonical = config(sealed_only=test_only)
    legacy = deepcopy(canonical)
    counts = legacy["benchmark"]["counts"]
    legacy["benchmark"]["counts"] = dict(
        train=counts["train"], gate=counts["val"], sealed=counts["test"]
    )
    baseline = prepared(tmp_path / "legacy", legacy, legacy_files=True, manifest_key=manifest_key)
    candidate = prepared(tmp_path / "canonical", canonical, manifest_key=manifest_key)
    before = {
        p.relative_to(baseline).as_posix(): p.read_bytes()
        for p in baseline.rglob("*")
        if p.is_file()
    }
    comparison.check_inputs(baseline, candidate)
    assert catalog.pair_condition(
        baseline, legacy, finished(frozen=True)
    ) == catalog.pair_condition(candidate, canonical, finished(frozen=True))
    assert before == {
        p.relative_to(baseline).as_posix(): p.read_bytes()
        for p in baseline.rglob("*")
        if p.is_file()
    }
    assert (baseline / "input/dataset/sealed.jsonl").exists()
    assert not (baseline / "input/dataset/test.jsonl").exists()


@pytest.mark.parametrize("manifest_key", ["sha256", "files_sha256"])
def test_paired_manifest_rejects_duplicate_legacy_and_canonical_member_declarations(
    tmp_path, manifest_key
):
    value = config()
    baseline = prepared(tmp_path / "baseline", value, manifest_key=manifest_key)
    candidate = prepared(tmp_path / "candidate", value, manifest_key=manifest_key)
    path = candidate / "input/dataset/manifest.json"
    manifest = json.loads(path.read_bytes())
    manifest[manifest_key]["sealed.jsonl"] = manifest[manifest_key]["test.jsonl"]
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="Conflicting old and new names"):
        comparison.check_inputs(baseline, candidate)


@pytest.mark.parametrize("filename", ["val.jsonl", "gate.jsonl"])
def test_test_only_pair_rejects_invented_validation_files_under_either_name(tmp_path, filename):
    value = config(sealed_only=True)
    baseline = prepared(tmp_path / "baseline", value, manifest_key="files_sha256")
    candidate = prepared(tmp_path / "candidate", value, manifest_key="files_sha256")
    (candidate / "input/dataset" / filename).write_bytes(b"invented-validation")
    with pytest.raises(ValueError, match="invented members: val"):
        comparison.check_inputs(baseline, candidate)


@pytest.mark.parametrize("name,allowed", [("AgentTarget", True), ("OtherTarget", False)])
@pytest.mark.parametrize(
    "module", ["corsi.adapters.targets.harness.agent", "corsi.adapters.targets.agent_target"]
)
def test_saved_target_alias_pairs_without_rewriting_inputs(tmp_path, name, allowed, module):
    baseline = prepared(tmp_path / "baseline", config())
    candidate = prepared(tmp_path / "candidate", config(attempts=1))
    path = candidate / "input/recipe.yaml"
    recipe = yaml.safe_load(path.read_text())
    recipe["target"]["adapter"].update(module=module, name=name)
    path.write_text(yaml.safe_dump(recipe))
    before = path.read_bytes()
    if allowed:
        comparison.check_inputs(baseline, candidate)
        assert path.read_bytes() == before
        recipe["target"]["adapter"]["config"]["container_image"] = "different-image"
        path.write_text(yaml.safe_dump(recipe))
        with pytest.raises(ValueError, match="Prepared Task adapters differ"):
            comparison.check_inputs(baseline, candidate)
    else:
        with pytest.raises(ValueError, match="Prepared Task adapters differ"):
            comparison.check_inputs(baseline, candidate)
        assert path.read_bytes() == before


def test_frozen_transfer_accepts_only_the_registered_legacy_target_alias(tmp_path, monkeypatch):
    _, candidate, _, config, _, proof = transfer_fixture(tmp_path, monkeypatch)
    path = candidate / "input/recipe.yaml"
    recipe = yaml.safe_load(path.read_text())
    recipe["target"]["adapter"].update(
        module="corsi.adapters.targets.harness.agent", name="AgentTarget"
    )
    path.write_text(yaml.safe_dump(recipe))
    before = path.read_bytes()
    provenance_before = (candidate / "input/transfer-provenance.json").read_bytes()
    comparison.transfer_inputs(candidate, config)
    assert path.read_bytes() == before
    assert (candidate / "input/transfer-provenance.json").read_bytes() == provenance_before
    proof["target_adapter"]["config"]["max_tokens"] += 1
    with pytest.raises(ValueError, match="Target adapter/model/budget differs"):
        comparison.transfer_inputs(candidate, config)
