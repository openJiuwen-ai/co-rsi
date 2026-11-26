# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""RRSI experience follows committed rounds and keeps frozen Gate references."""

import pytest

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from tests.support.rrsi import recipe
from tests.support.rrsi_experience_fixtures import configured, proposals


@pytest.mark.parametrize(
    "checkpoint", ["rrsi:candidate:saved", "rrsi:terminal:committed", "experience:committed"]
)
def test_resume_projects_once_and_keeps_round_siblings_isolated(tmp_path, checkpoint):
    directory = tmp_path / "run"

    class Interrupted(BaseException):
        pass

    def stop(point):
        if point == checkpoint:
            raise Interrupted()

    # A rejection creates a terminal before the round decision; it must not
    # leak into the next sibling after recovery.
    with create_run(
        configured(tmp_path, reject_critic=checkpoint == "rrsi:candidate:saved"), run_dir=directory
    ) as run:
        run._kernel.checkpoint = stop
        with pytest.raises(Interrupted):
            run.run()
    with resume_run(directory) as run:
        result = run.run()
        assert result["reason"] == "attempt_limit"
        rows = run._kernel.archive.query(kind="experience_recorded")
        assert [r["event"]["attempt_id"] for r in rows] == [f"attempt-{i}" for i in range(4)]
        assert run.run() == result
        assert len(run._kernel.archive.query(kind="experience_recorded")) == 4
    calls = proposals(tmp_path)
    assert len(calls) == 4
    assert all("experience_history" not in call for call in calls[:2])
    assert all(call["experience_history"]["total"] == 2 for call in calls[2:])


def test_model_summary_is_not_recalled_after_committed_experience_recovery(tmp_path):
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
    directory = tmp_path / "run"

    class Interrupted(BaseException):
        pass

    def stop(point):
        if point == "experience:committed":
            raise Interrupted()

    with create_run(normalize_recipe(value, base_dir=tmp_path), run_dir=directory) as run:
        run._kernel.checkpoint = stop
        with pytest.raises(Interrupted):
            run.run()
    with resume_run(directory) as run:
        result = run.run()
        assert result["reason"] == "attempt_limit"
        rows = run._kernel.archive.query(kind="experience_recorded")
        assert len(rows) == 2
        assert all(row["event"]["experience"]["summary_source"] == "operator" for row in rows)
        assert len((tmp_path / "summary-model.jsonl").read_text().splitlines()) == 2
        assert run.run() == result
        assert len((tmp_path / "summary-model.jsonl").read_text().splitlines()) == 2
