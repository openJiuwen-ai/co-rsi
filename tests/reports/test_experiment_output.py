# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Reading views separate configured scope from complete, authoritative results."""

import csv
import io
import json
from pathlib import Path

import pytest

from corsi.reports import publication as output
from corsi.run import experiment_run as workflow
from tests.support.experiment_profiles import write_experiment_profile

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def reading_view_preflight(monkeypatch):
    """These unit tests use fake archives; real preflight is covered by integration tests."""
    from corsi import doctor
    from corsi.kernel import recipe
    from corsi.run import experiment

    def validate(path, destination, **kwargs):
        resolved = experiment.load_experiment(path)
        if kwargs.get("cancelled", lambda: False)():
            raise InterruptedError("Cancelled before preparation")
        return dict(resolved=resolved, checked_recipe=recipe.ResolvedRecipe({}, {}))

    monkeypatch.setattr(experiment, "validate_experiment", validate)
    monkeypatch.setattr(recipe, "load_recipe", lambda *a, **kw: recipe.ResolvedRecipe({}, {}))
    monkeypatch.setattr(doctor, "environment_checks", lambda *a, **kw: [])
    # This fixture has no real archive or snapshots. Public-flow integration
    # tests exercise the authoritative usage interpretation separately.
    from corsi.reports import usage as experiment_usage

    monkeypatch.setattr(
        experiment_usage,
        "interpretation",
        lambda directory, report: dict(
            deterministic_grading_records=0,
            **{
                key: report["usage"].get(key, 0)
                for key in ("incomplete_usage", "unknown_call_counts", "incomplete_cost")
            },
        ),
    )


@pytest.fixture
def directory(tmp_path):
    config = write_experiment_profile(tmp_path / "searchqa.yaml", "searchqa")
    root = workflow._initialize(tmp_path / "experiment", config)
    (root / "run").mkdir()
    (root / "run/archive.jsonl").write_text("test report boundary")
    return root


@pytest.fixture
def report():
    return dict(
        status="stopped",
        reason="attempt_limit",
        complete_read=True,
        root_id="root",
        selected_version="child",
        attempts=[
            dict(
                attempt_id="attempt-0",
                terminal=dict(
                    event=dict(
                        status="promoted",
                        reason="quality improved",
                        parent=dict(snapshot_id="root"),
                        candidate=dict(snapshot_id="child"),
                    )
                ),
            )
        ],
        evaluations=[
            dict(
                evaluation_id="baseline",
                snapshot_id="root",
                split="val",
                complete=True,
                coverage=1,
                planned=4,
                valid=4,
                metrics=dict(correct=0.5, f1=0.75, tokens=100),
            ),
            dict(
                evaluation_id="test-audit",
                snapshot_id="child",
                split="test",
                complete=True,
                coverage=1,
                planned=8,
                valid=8,
                metrics=dict(correct=0.75, f1=0.9, tokens=110),
            ),
        ],
        usage=dict(
            known_calls=12,
            known_tokens=1320,
            incomplete_usage=0,
            unknown_call_counts=0,
            incomplete_cost=12,
        ),
    )


def test_views_show_configured_scope_and_actual_results_without_mutating_run(
    directory, report, monkeypatch
):
    monkeypatch.setattr(output, "read_report", lambda _: report)
    before = {p.name: p.read_bytes() for p in (directory / "run").iterdir()}
    result = output.summarize(directory)
    assert result["final_complete"] and result["metrics"]["correct"] == 0.75
    entry = (directory / "README.md").read_text()
    summary = (directory / "reports/summary.md").read_text()
    assert "配置题量 4/4/8" in entry and "实际记录 1 次，晋升 1 次" in entry
    assert "Hard=75.00%" in entry and "1320" in entry and "不代表免费" in entry
    assert "../README.md" in summary and "Hard=" not in summary
    assert "初始验证（Validation）" in entry and "test-audit" not in entry
    rows = list(csv.DictReader(io.StringIO((directory / "reports/evaluations.csv").read_text())))
    assert rows[-1]["split"] == "test" and float(rows[-1]["correct"]) == 0.75
    assert json.loads((directory / "reports/report.json").read_text()) == report
    assert {p.name: p.read_bytes() for p in (directory / "run").iterdir()} == before


def test_available_pool_is_distinct_from_configured_sample_and_private_members(
    directory, report, monkeypatch
):
    dataset = directory / "input/dataset"
    dataset.mkdir(parents=True)
    (dataset / "manifest.json").write_text(
        json.dumps(
            dict(
                native_roles=dict(train="train", val="dev", test="test"),
                source=dict(counts=dict(train=150, dev=150, test=300)),
                eligible_counts=dict(train=16, val=10, test=271),
                members=dict(train=["PRIVATE_MEMBER_ID"]),
            )
        )
    )
    monkeypatch.setattr(output, "read_report", lambda _: report)
    output.summarize(directory)
    text = (directory / "README.md").read_text()
    assert "4 / 4 / 8" in text and "150 / 150 / 300" in text and "16 / 10 / 271" in text
    assert "PRIVATE_MEMBER_ID" not in text


@pytest.mark.parametrize(
    "condition", ["missing", "incomplete", "wrong_snapshot", "early_stop", "truncated"]
)
def test_missing_or_incomplete_final_is_not_a_zero_score(directory, report, monkeypatch, condition):
    if condition == "missing":
        report["evaluations"].pop()
    elif condition == "incomplete":
        report["evaluations"][-1].update(complete=False, coverage=0.5, metrics=dict(correct=0))
    elif condition == "wrong_snapshot":
        report["evaluations"][-1]["snapshot_id"] = "unselected"
    elif condition == "early_stop":
        report["reason"] = "budget_exhausted"
    else:
        report["complete_read"] = False
    monkeypatch.setattr(output, "read_report", lambda _: report)
    result = output.summarize(directory)
    assert result["metrics"] is None and not result["final_complete"]
    assert "暂无完整最终成绩（不记为零分）" in (directory / "README.md").read_text()
    if condition == "incomplete":
        rows = list(
            csv.DictReader(io.StringIO((directory / "reports/evaluations.csv").read_text()))
        )
        assert rows[-1]["correct"] == ""


def test_redaction_markup_and_csv_formula_strings(directory, report, monkeypatch):
    secret = "private-output-test-key"
    monkeypatch.setenv("CORSI_OUTPUT_API_KEY", secret)
    report["attempts"][0]["terminal"]["event"]["reason"] = "=SUM(1,2)|<script>" + secret
    monkeypatch.setattr(output, "read_report", lambda _: report)
    output.summarize(directory)
    summary = (directory / "README.md").read_text()
    assert secret not in summary and "&lt;script&gt;" in summary and "\\|" in summary
    rows = list(csv.DictReader(io.StringIO((directory / "reports/attempts.csv").read_text())))
    assert rows[0]["reason"].startswith("'=SUM")
    with workflow.stage(directory, "test"):
        print(secret[:7], end="")
        print(secret[7:])
    assert secret not in (directory / "logs/test.log").read_text()


def test_unreadable_archive_still_has_reading_entry(directory, monkeypatch):
    def corrupt(_):
        raise RuntimeError("archive checksum mismatch")

    monkeypatch.setattr(output, "read_report", corrupt)
    result = output.summarize(directory)
    assert result["status"] == "unreadable" and not result["final_complete"]
    assert "无法完整读取" in (directory / "README.md").read_text()


def test_export_ownership_and_batch_only_recognizes_new_experiments(tmp_path, report, monkeypatch):
    batch = tmp_path / "batch"
    config = write_experiment_profile(tmp_path / "searchqa.yaml", "searchqa")
    experiment = workflow._initialize(batch / "experiments/QA test", config)
    (batch / "experiments/legacy").mkdir()
    output.summarize(experiment)
    with output.owner(experiment, "reports/.write.lock"):
        with pytest.raises(ValueError, match="busy"):
            output.summarize(experiment)
    result = output.batch_index(batch)
    assert result["experiments"] == 1 and result["model_calls"] == 0
    assert "QA%20test/README.md" in (batch / "README.md").read_text()
    assert (batch / "experiments/legacy").is_dir()
    (batch / "README.md").write_text("manually maintained")
    result = output.batch_index(batch)
    assert (batch / "README.md").read_text() == "manually maintained"
    assert Path(result["readme"]).name == "EXPERIMENTS.md"
    assert (batch / "EXPERIMENTS.md").is_file()


@pytest.mark.parametrize(
    "benchmark,label,has_f1",
    [
        ("searchqa", "Hard", True),
        ("nq", "EM", True),
        ("musique", "EM", True),
        ("aime", "Accuracy", False),
    ],
)
def test_batch_preserves_metric_protocol(tmp_path, report, monkeypatch, benchmark, label, has_f1):
    batch = tmp_path / "batch"
    config = write_experiment_profile(tmp_path / "experiment.yaml", benchmark)
    experiment = workflow._initialize(batch / "experiments/test", config)
    (experiment / "run").mkdir()
    (experiment / "run/archive.jsonl").write_text("report boundary")
    if not has_f1:
        report["evaluations"][-1]["metrics"].pop("f1")
    monkeypatch.setattr(output, "read_report", lambda _: report)
    output.batch_index(batch)
    text = (batch / "README.md").read_text()
    assert f"{label}=0.75" in text
    assert ("F1=" in text) == has_f1
    if label != "EM":
        assert "EM=" not in text


def test_batch_exposes_failed_command_without_partial_final_score(tmp_path, report, monkeypatch):
    batch = tmp_path / "batch"
    config = write_experiment_profile(tmp_path / "searchqa.yaml", "searchqa")
    experiment = workflow._initialize(batch / "experiments/test", config)
    (experiment / "run").mkdir()
    (experiment / "run/archive.jsonl").write_text("report boundary")
    report["evaluations"][-1].update(complete=False, coverage=0.5, valid=4)
    monkeypatch.setattr(output, "read_report", lambda _: report)
    output.publish(
        experiment,
        "logs/last-command.json",
        json.dumps(dict(stage="run", outcome="failed", error="incomplete target")),
    )
    output.batch_index(batch)
    text = (batch / "README.md").read_text()
    assert "最近 run：failed" in text and "暂无完整成绩" in text
    assert "F1=" not in text and "Hard=" not in text


def test_failure_scored_final_shows_fixed_denominator(directory, report, monkeypatch):
    report.update(reason="evaluation_only", mode="frozen_evaluation")
    report["evaluations"][-1].update(
        coverage=0.5,
        valid=4,
        failure_scored=4,
        denominator=8,
        conditions=dict(require_all_attempted=True),
    )
    monkeypatch.setattr(output, "read_report", lambda _: report)
    result = output.summarize(directory)
    assert result["final_complete"] and result["metrics"]["correct"] == 0.75
    summary = (directory / "README.md").read_text()
    assert "失败计分 4" in summary and "评分分母 8" in summary
    rows = list(csv.DictReader(io.StringIO((directory / "reports/evaluations.csv").read_text())))
    assert rows[-1]["denominator"] == "8" and rows[-1]["coverage"] == "0.5"


def pure_baseline(directory, report, monkeypatch):
    meta = output.metadata(directory)
    meta["experiment"]["config"]["loop"]["max_attempts"] = 0
    output.publish(directory, "reports/experiment.json", json.dumps(meta))
    report.update(
        reason="evaluation_only", mode="frozen_evaluation", attempts=[], selected_version="root"
    )
    report["evaluations"] = [dict(report["evaluations"][-1], snapshot_id="root")]
    monkeypatch.setattr(output, "read_report", lambda _: report)


def test_new_baseline_has_one_reading_entry_and_no_empty_artifacts(directory, report, monkeypatch):
    pure_baseline(directory, report, monkeypatch)
    output.summarize(directory)
    entry = (directory / "README.md").read_text()
    assert "最终成绩" in entry and "没有运行演进" in entry
    assert "候选明细" not in entry and "问题诊断 | 0" not in entry
    assert not (directory / "changes.md").exists()
    assert not (directory / "reports/attempts.csv").exists()
    assert not (directory / "reports/task-failures.csv").exists()
    assert "../README.md" in (directory / "reports/summary.md").read_text()


def test_old_empty_exports_and_baseline_changes_are_retained(directory, report, monkeypatch):
    pure_baseline(directory, report, monkeypatch)
    (directory / "changes.md").write_text("historical page retained")
    (directory / "reports/attempts.csv").write_text("stale export")
    (directory / "reports/task-failures.csv").write_text("stale export")
    output.summarize(directory)
    assert (directory / "changes.md").read_text() == "historical page retained"
    assert "stale export" not in (directory / "reports/attempts.csv").read_text()
    assert "stale export" not in (directory / "reports/task-failures.csv").read_text()
    assert (directory / "reports/attempts.csv").is_file() and (
        directory / "reports/task-failures.csv"
    ).is_file()
