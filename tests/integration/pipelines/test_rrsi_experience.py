# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""RRSI experience follows committed rounds and keeps frozen Gate references."""

import time

import pytest

from corsi.kernel.assembly import create_run
from corsi.kernel.recipe import normalize_recipe
from corsi.kernel.state.experience import evidence_for
from tests.support.rrsi import recipe
from tests.support.rrsi_experience_fixtures import configured, proposals


def test_completed_round_experience_reaches_next_round_with_actual_gate_refs(tmp_path):
    with create_run(configured(tmp_path), run_dir=tmp_path / "run") as run:
        calls = []
        execute = run._kernel.executor.execute

        def observe(execution_id, operator, method, args, **kwargs):
            if method == "summarize":
                calls.append((kwargs.get("deadline"), callable(kwargs.get("cancelled"))))
            return execute(execution_id, operator, method, args, **kwargs)

        run._kernel.executor.execute = observe
        result = run.run()
        assert result["reason"] == "attempt_limit"
        assert calls == [(run._kernel.deadline, True)] * 4
        rows = [
            r["event"]["experience"] for r in run._kernel.archive.query(kind="experience_recorded")
        ]
        assert [row["attempt_id"] for row in rows] == [f"attempt-{i}" for i in range(4)]
        for row in rows:
            event = run._kernel.archive.get(row["attempt_id"] + ":terminal")["event"]
            gates = [ref["evaluation_id"] for ref in event["evaluation_refs"]]
            assert [
                item["evaluation_id"] for item in row["evaluations"] if item["split"] == "val"
            ] == gates
        first = run._kernel.archive.get("attempt-0:terminal")["event"]
        with pytest.raises(ValueError, match="does not match"):
            evidence_for(run._kernel, first, parent_val_evaluation="attempt-3:candidate-val")
        before = (tmp_path / "worker.jsonl").read_text()
        assert run.run() == result
        assert len(run._kernel.archive.query(kind="experience_recorded")) == 4
        assert (tmp_path / "worker.jsonl").read_text() == before

    calls = proposals(tmp_path)
    assert len(calls) == 4
    assert all("experience_history" not in call for call in calls[:2])
    for call in calls[2:]:
        history = call["experience_history"]
        assert history["total"] == 2 and history["omitted"] == 0
        assert [r["attempt_id"] for r in history["records"]] == ["attempt-0", "attempt-1"]
        assert all(e["split"] == "val" for r in history["records"] for e in r["evaluations"])


def test_expired_run_records_facts_without_starting_experience_model(tmp_path):
    value = recipe(tmp_path, attempts=2)
    value["experience"] = dict(
        operator=dict(use="model_summary"),
        model=dict(
            client=dict(
                module="tests.support.recipe_components",
                name="OfflineModel",
                config=dict(log="summary-model.jsonl"),
            ),
            provider="test",
            model_name="offline",
        ),
    )
    with create_run(normalize_recipe(value, base_dir=tmp_path), run_dir=tmp_path / "run") as run:

        def expire(point):
            if point == "experience:before":
                run._kernel.deadline = time.time() - 1

        run._kernel.checkpoint = expire
        result = run.run()
        assert result["reason"] == "deadline"
        rows = run._kernel.archive.query(kind="experience_recorded")
        assert len(rows) == 2
        assert all(
            row["event"]["experience"]["summary_source"] == "facts_only_fallback" for row in rows
        )
        assert not (tmp_path / "summary-model.jsonl").exists()
