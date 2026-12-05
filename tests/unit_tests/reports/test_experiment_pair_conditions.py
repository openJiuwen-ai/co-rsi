# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Pairing keys follow Task conditions and audited initial transfer resources."""

import json

import pytest
import yaml

from corsi.contracts.models import FileState
from corsi.reports import catalog as catalog
from corsi.reports import comparison as comparison
from corsi.reports import publication
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore, build_snapshot
from tests.unit_tests.reports.pair_conditions import (
    config,
    finished,
    identities,
    prepared,
    transfer_fixture,
)

pytestmark = pytest.mark.unit


def read_catalog(root, reports, monkeypatch):
    by_run = {}
    for experiment, report in reports.items():
        run = experiment / "run"
        store = SnapshotStore(run, FileRules(lambda _: True, "catalog fixture"))
        source = (experiment / "input/source/prompts/system.md").read_bytes()
        initial = store.save(build_snapshot({"prompts/system.md": FileState(source)}))
        selected = initial
        if report["selected_version"] != report["root_id"]:
            selected = store.save(
                build_snapshot({"prompts/system.md": FileState(b"edited")}, parent=initial)
            )
        by_run[run] = dict(
            report,
            root_id=initial.snapshot_id,
            selected_version=selected.snapshot_id,
            evaluations=[
                dict(evaluation, snapshot_id=selected.snapshot_id)
                for evaluation in report["evaluations"]
            ],
        )
    monkeypatch.setattr(publication, "read_report", by_run.__getitem__)
    result = catalog.catalog_index(root)
    assert not result["unreadable"], result["unreadable"]
    assert result["experiments"] == len(reports)
    return (root / "README.md").read_text(encoding="utf-8"), result["comparisons"]


def test_two_output_budgets_find_their_own_baseline(tmp_path, monkeypatch):
    identities(monkeypatch)
    reports = {}
    for tokens in (16384, 32768):
        for kind, attempts in (("baseline", 0), ("evolution", 1)):
            value = config(tokens, name=f"{kind}-{tokens}", attempts=attempts)
            root = prepared(tmp_path / value["name"], value)
            reports[root] = finished(0.5 if not attempts else 0.75, frozen=not attempts)
    text, proofs = read_catalog(tmp_path, reports, monkeypatch)
    assert len(proofs) == 2 and all(p["passed"] for p in proofs)
    assert {(p["baseline"], p["candidate"]) for p in proofs} == {
        ("baseline-16384", "evolution-16384"),
        ("baseline-32768", "evolution-32768"),
    }
    assert "基线不唯一" not in text


@pytest.mark.parametrize(
    "change",
    ["resources", "members", "public_input", "private", "scoring", "model", "prepared_target"],
)
def test_conditions_do_not_merge_distinct_execution_inputs(tmp_path, monkeypatch, change):
    identities(monkeypatch)
    left, right = config(), config(attempts=1)
    baseline, candidate = (
        prepared(tmp_path / "baseline", left),
        prepared(tmp_path / "candidate", right, change=change),
    )
    a, b = finished(frozen=True), finished(0.75)
    if change == "resources":
        (candidate / "input/source/prompts/system.md").write_bytes(b"other initial")
    elif change == "model":
        b["model"] = "different"
    elif change == "prepared_target":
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


def test_test_only_comparison_uses_members_from_archive(tmp_path):
    left, right = config(sealed_only=True), config(sealed_only=True)
    baseline, candidate = (
        prepared(tmp_path / "baseline", left),
        prepared(tmp_path / "candidate", right),
    )
    assert (
        comparison.check_inputs(baseline, candidate)[1]
        == comparison.check_inputs(baseline, candidate)[2]
    )
    (candidate / "input/dataset").mkdir()
    (candidate / "input/dataset/train.jsonl").write_bytes(b"uncommitted")
    comparison.check_inputs(baseline, candidate)


def test_frozen_transfer_groups_with_audited_source_initial_resources(tmp_path, monkeypatch):
    from corsi.reports import verify_experiment_pair

    baseline, candidate, left, right, source_report, provenance = transfer_fixture(
        tmp_path, monkeypatch
    )
    from corsi.substrate import reporting

    def read_transfer(path):
        report = reporting.read_report(path)
        return dict(report, selected_version=report["root_id"])

    monkeypatch.setattr(verify_experiment_pair, "read_report", read_transfer)
    result = verify_experiment_pair.verify(baseline, candidate, source_run=right["transfer_from"])
    assert result["passed"] and result["mode"] == "frozen_transfer"
    assert result["model_calls"] == 0
    assert result["source_selected_version"] == provenance["selected_version"]
    assert result["source_selected_initial"] is False
    assert result["changed_input_files"] == sorted(provenance["files"])
    a, b = finished(frozen=True), finished(0.75, frozen=True)
    assert catalog.pair_condition(baseline, left, a) == catalog.pair_condition(candidate, right, b)
    assert comparison.tree(baseline / "input/source") != comparison.tree(candidate / "input/source")
    _, proofs = read_catalog(tmp_path, {baseline: a, candidate: b}, monkeypatch)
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


def test_pair_checks_members_and_private_hashes_without_materialized_dataset(tmp_path, monkeypatch):
    identities(monkeypatch)
    baseline = prepared(tmp_path / "baseline", config())
    for changed, diagnostic in (
        ("members", "task members"), ("public_input", "task members"),
        ("private", "private scoring"), ("scoring", "scoring or execution"),
    ):
        candidate = prepared(tmp_path / changed, config(attempts=1), change=changed)
        with pytest.raises(ValueError, match=diagnostic):
            comparison.check_inputs(baseline, candidate)


def test_catalog_compares_non_percentage_primary_and_retains_direction(tmp_path, monkeypatch):
    identities(monkeypatch)
    baseline = prepared(tmp_path / "baseline", config(), elapsed=True)
    candidate = prepared(tmp_path / "candidate", config(attempts=1), elapsed=True)
    reports = {
        baseline: finished(5, frozen=True, elapsed=True),
        candidate: finished(3, elapsed=True),
    }
    text, proofs = read_catalog(tmp_path, reports, monkeypatch)
    assert "Elapsed=5 s" in text and "Elapsed=3 s" in text
    proof, = proofs
    assert proof["passed"] and proof["delta"] == -2 and proof["unit"] == "s"
    assert proof["direction"] == "minimize" and proof["primary_metric"] == "elapsed"
    assert "差值 -2 s" in proof["message"] and "delta_percentage_points" not in proof


def test_ace_train_artifact_does_not_prevent_pairing_under_same_scoring(tmp_path, monkeypatch):
    identities(monkeypatch)
    baseline = prepared(tmp_path / "baseline", config())
    candidate = prepared(tmp_path / "ace", config(attempts=1), change="ace")
    unrelated = prepared(tmp_path / "unrelated", config(), change="runtime")
    reports = {
        baseline: finished(frozen=True),
        candidate: finished(runtime=comparison.benchmark_condition(candidate)["runtime"]),
        unrelated: finished(frozen=True, runtime="different-run"),
    }
    _, proofs = read_catalog(tmp_path, reports, monkeypatch)
    proof, = proofs
    assert proof["passed"] and proof["baseline"] == baseline.name
    reports[candidate]["evaluations"][0]["conditions"]["runtime"] = "unrelated"
    result = catalog.compare(baseline, candidate, reports)
    assert not result["passed"] and "runtime differs" in result["message"]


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
    _, candidate, _, transfer_config, _, proof = transfer_fixture(tmp_path, monkeypatch)
    path = candidate / "input/recipe.yaml"
    recipe = yaml.safe_load(path.read_text())
    recipe["target"]["adapter"].update(
        module="corsi.adapters.targets.harness.agent", name="AgentTarget"
    )
    path.write_text(yaml.safe_dump(recipe))
    before = path.read_bytes()
    provenance_before = (candidate / "input/transfer-provenance.json").read_bytes()
    comparison.transfer_inputs(candidate, transfer_config)
    assert path.read_bytes() == before
    assert (candidate / "input/transfer-provenance.json").read_bytes() == provenance_before
    proof["target_adapter"]["config"]["max_tokens"] += 1
    with pytest.raises(ValueError, match="Target adapter/model/budget differs"):
        comparison.transfer_inputs(candidate, transfer_config)
